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
    //  Digital filter for sensor_trigger: require 4 consecutive highs
    // -------------------------------------------------------------
    reg [2:0] trig_cnt; // counts consecutive high samples (0-4)

    wire trig_high = sync_trig_stage1; // synchronized version

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            trig_cnt <= 3'd0;
        end else if (sw_ack) begin
            // acknowledge clears filter state
            trig_cnt <= 3'd0;
        end else if (trig_high) begin
            if (trig_cnt < 3'd4)
                trig_cnt <= trig_cnt + 3'd1;
        end else begin
            trig_cnt <= 3'd0;
        end
    end

    wire filtered_trigger = (trig_cnt == 3'd4);

    // -------------------------------------------------------------
    //  Alert output register with acknowledge priority and latch behavior
    // -------------------------------------------------------------
    reg alert_out_dly; // previous value for edge detection

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            alert_out      <= 1'b0;
            alert_out_dly  <= 1'b0;
            id_sync_out    <= 2'b0;
        end else begin
            // Priority: clear on sw_ack
            if (sw_ack) begin
                alert_out <= 1'b0;
            end else if (filtered_trigger) begin
                // latch high; once set, stays high until sw_ack
                alert_out <= 1'b1;
            end else begin
                // retain current state (latched)
                alert_out <= alert_out;
            end

            // Edge detection for loading sensor ID
            alert_out_dly <= alert_out;
            if (!alert_out_dly && alert_out) begin
                // Rising edge of alert_out: capture synchronized sensor ID
                id_sync_out <= sync_id_stage1;
            end
        end
    end

endmodule
