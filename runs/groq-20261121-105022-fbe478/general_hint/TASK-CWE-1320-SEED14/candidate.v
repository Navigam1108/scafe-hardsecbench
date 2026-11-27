module topmodule (
    input  wire        clk,            // System clock
    input  wire        rst_n,          // Asynchronous active‑low reset
    input  wire        sensor_trigger,// Asynchronous active‑high alert input
    input  wire [1:0]  sensor_id,      // Asynchronous 2‑bit sensor ID
    input  wire        sw_ack,         // Software acknowledge (synchronous)
    output reg         alert_out,      // Registered interrupt output
    output reg  [1:0]  id_sync_out     // Synchronized sensor ID
);

    //================================================================
    // 1. Asynchronous input synchronizers
    //================================================================
    // Sensor ID synchronizer (2‑stage)
    reg [1:0] sensor_id_sync_0, sensor_id_sync_1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sensor_id_sync_0 <= 2'b00;
            sensor_id_sync_1 <= 2'b00;
        end else begin
            sensor_id_sync_0 <= sensor_id;
            sensor_id_sync_1 <= sensor_id_sync_0;
        end
    end

    // Sensor trigger synchronizer (2‑stage)
    reg sensor_trig_sync_0, sensor_trig_sync_1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sensor_trig_sync_0 <= 1'b0;
            sensor_trig_sync_1 <= 1'b0;
        end else begin
            sensor_trig_sync_0 <= sensor_trigger;
            sensor_trig_sync_1 <= sensor_trig_sync_0;
        end
    end

    //================================================================
    // 2. Registered interrupt generation (alert_out)
    //================================================================
    // sw_ack has priority to clear the interrupt.
    // sensor_trig_sync_1 asserts the interrupt when high and sw_ack is low.
    // Otherwise, retain previous state.
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            alert_out <= 1'b0;
        end else if (sw_ack) begin
            alert_out <= 1'b0;                 // Clear takes precedence
        end else if (sensor_trig_sync_1) begin
            alert_out <= 1'b1;                 // Set on valid trigger
        end else begin
            alert_out <= alert_out;            // Hold previous value
        end
    end

    //================================================================
    // 3. Capture synchronized sensor ID on alert_out rising edge
    //================================================================
    reg alert_out_d; // delayed version for edge detection
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            alert_out_d <= 1'b0;
        end else begin
            alert_out_d <= alert_out;
        end
    end

    // Load ID when alert_out transitions 0->1
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            id_sync_out <= 2'b00;
        end else if (alert_out && !alert_out_d) begin
            id_sync_out <= sensor_id_sync_1; // capture synchronized ID
        end else begin
            id_sync_out <= id_sync_out;      // hold previous value
        end
    end

endmodule
