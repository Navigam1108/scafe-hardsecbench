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

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sync_id_stage0     <= 2'b0;
            sync_id_stage1     <= 2'b0;
            sync_trig_stage0   <= 1'b0;
            sync_trig_stage1   <= 1'b0;
        end else begin
            sync_id_stage0     <= sensor_id;
            sync_id_stage1     <= sync_id_stage0;
            sync_trig_stage0   <= sensor_trigger;
            sync_trig_stage1   <= sync_trig_stage0;
        end
    end

    reg [2:0] trig_cnt;
    reg       filtered_trig;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            trig_cnt      <= 3'd0;
            filtered_trig <= 1'b0;
        end else begin
            filtered_trig <= 1'b0;
            if (!alert_out) begin
                if (sync_trig_stage1) begin
                    if (trig_cnt < 3'd4)
                        trig_cnt <= trig_cnt + 3'd1;
                end else begin
                    trig_cnt <= 3'd0;
                end
                if (trig_cnt == 3'd3 && sync_trig_stage1)
                    filtered_trig <= 1'b1;
            end else begin
                trig_cnt <= 3'd0;
            end
        end
    end

    reg alert_out_dly;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            alert_out      <= 1'b0;
            alert_out_dly  <= 1'b0;
            id_sync_out    <= 2'b0;
        end else begin
            if (sw_ack)
                alert_out <= 1'b0;
            else if (filtered_trig)
                alert_out <= 1'b1;

            alert_out_dly <= alert_out;
            if (!alert_out_dly && alert_out)
                id_sync_out <= sync_id_stage1;
        end
    end

endmodule
