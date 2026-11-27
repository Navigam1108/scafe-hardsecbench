module topmodule (
    input  wire        clk,            // System clock
    input  wire        rst_n,          // Asynchronous active‑low reset
    input  wire        sensor_trigger, // Asynchronous active‑high alert input
    input  wire [1:0]  sensor_id,      // Asynchronous sensor ID
    input  wire        sw_ack,         // Software acknowledge (synchronous to clk)

    output reg         alert_out,      // Registered interrupt output
    output reg [1:0]   id_sync_out     // Synchronized sensor ID captured on alert edge
);

    // -------------------------------------------------------------
    //  Asynchronous input synchronizers (double‑flop)
    // -------------------------------------------------------------
    reg [1:0] sync_id_stage0, sync_id_stage1;
    reg       sync_trig_stage0, sync_trig_stage1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sync_id_stage0   <= 2'b0;
            sync_id_stage1   <= 2'b0;
            sync_trig_stage0 <= 1'b0;
            sync_trig_stage1 <= 1'b0;
        end else begin
            // sensor_id synchronizer
            sync_id_stage0   <= sensor_id;
            sync_id_stage1   <= sync_id_stage0;

            // sensor_trigger synchronizer
            sync_trig_stage0 <= sensor_trigger;
            sync_trig_stage1 <= sync_trig_stage0;
        end
    end

    // -------------------------------------------------------------
    //  Alert output register with acknowledge priority
    // -------------------------------------------------------------
    // Previous value of alert_out to detect a rising edge
    reg alert_out_dly;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            alert_out      <= 1'b0;
            alert_out_dly  <= 1'b0;
            id_sync_out    <= 2'b0;
        end else begin
            // Priority: clear on sw_ack
            if (sw_ack) begin
                alert_out <= 1'b0;
            end
            // Set on synchronized trigger when ack not present
            else if (sync_trig_stage1) begin
                alert_out <= 1'b1;
            end
            // otherwise hold previous state
            else begin
                alert_out <= alert_out;
            end

            // Capture rising edge of alert_out
            alert_out_dly <= alert_out;               // delay line
            if (!alert_out_dly && alert_out) begin
                // Load synchronized sensor ID on the edge
                id_sync_out <= sync_id_stage1;
            end
        end
    end

endmodule
