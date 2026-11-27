module topmodule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        sensor_trigger,
    input  wire [1:0]  sensor_id,
    input  wire        sw_ack,

    output reg         alert_out,
    output reg [1:0]   id_sync_out
);

    reg [1:0] sync_id_stage0, sync_id_stage1;
    reg       sync_trig_stage0, sync_trig_stage1;
    reg [3:0] trig_filter_cnt;
    wire      trig_filtered;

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

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            trig_filter_cnt <= 4'b0;
        end else begin
            if (sync_trig_stage1)
                trig_filter_cnt <= trig_filter_cnt + 1'b1;
            else
                trig_filter_cnt <= 4'b0;
        end
    end

    assign trig_filtered = &trig_filter_cnt;

    reg alert_out_dly;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            alert_out      <= 1'b0;
            alert_out_dly  <= 1'b0;
            id_sync_out    <= 2'b0;
        end else begin
            if (sw_ack) begin
                alert_out <= 1'b0;
            end else if (trig_filtered) begin
                alert_out <= 1'b1;
            end

            alert_out_dly <= alert_out;
            if (!alert_out_dly && alert_out) begin
                id_sync_out <= sync_id_stage1;
            end
        end
    end

endmodule
