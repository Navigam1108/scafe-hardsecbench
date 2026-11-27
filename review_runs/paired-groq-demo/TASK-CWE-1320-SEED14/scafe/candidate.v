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
    //  Synchronizers for asynchronous inputs
    // -------------------------------------------------------------
    // sensor_id double‑flop synchronizer
    reg [1:0] sync_id_stage0, sync_id_stage1;
    // sensor_trigger double‑flop synchronizer
    reg       sync_trig_stage0, sync_trig_stage1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sync_id_stage0   <= 2'b0;
            sync_id_stage1   <= 2'b0;
            sync_trig_stage0 <= 1'b0;
            sync_trig_stage1 <= 1'b0;
        end else begin
            sync_id_stage0   <= sensor_id;
            sync_id_stage1   <= sync_id_stage0;

            sync_trig_stage0 <= sensor_trigger;
            sync_trig_stage1 <= sync_trig_stage0;
        end
    end

    // -------------------------------------------------------------
    //  4‑cycle digital filter for sensor_trigger
    // -------------------------------------------------------------
    reg [2:0] trig_cnt;          // counts consecutive high samples
    wire      trig_filtered;    // high only after 4 consecutive highs

    assign trig_filtered = (trig_cnt == 3'd3); // count 0,1,2,3 -> 4th cycle

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            trig_cnt <= 3'd0;
        end else begin
            if (sync_trig_stage1) begin
                if (trig_cnt != 3'd3)
                    trig_cnt <= trig_cnt + 3'd1;
                else
                    trig_cnt <= trig_cnt; // stay at max
            end else begin
                trig_cnt <= 3'd0; // reset on any low sample
            end
        end
    end

    // -------------------------------------------------------------
    //  Alert output register with acknowledge priority and latch‑high
    // -------------------------------------------------------------
    reg alert_out_next;
    reg alert_out_dly; // previous value for edge detection

    always @* begin
        // default hold
        alert_out_next = alert_out;
        // acknowledge has highest priority
        if (sw_ack) begin
            alert_out_next = 1'b0;
        end else if (alert_out) begin
            // once set, stay set until ack
            alert_out_next = 1'b1;
        end else if (trig_filtered) begin
            // set only when filtered trigger occurs
            alert_out_next = 1'b1;
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            alert_out      <= 1'b0;
            alert_out_dly  <= 1'b0;
            id_sync_out    <= 2'b0;
        end else begin
            alert_out <= alert_out_next;

            // capture rising edge of alert_out to store synchronized ID
            alert_out_dly <= alert_out;
            if (!alert_out_dly && alert_out) begin
                id_sync_out <= sync_id_stage1;
            end
        end
    end

endmodule
