module topmodule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       sensor_trigger,
    input  wire [1:0] sensor_id,
    input  wire       sw_ack,
    output reg        alert_out,
    output reg [1:0]  id_sync_out
);

    reg [1:0] sync_id_stage0;
    reg [1:0] sync_id_stage1;
    reg       sync_trig_stage0;
    reg       sync_trig_stage1;
    reg [2:0] trigger_high_count;

    wire trigger_valid;

    assign trigger_valid = sync_trig_stage1 &&
                           (trigger_high_count == 3'd3);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sync_id_stage0    <= 2'b00;
            sync_id_stage1    <= 2'b00;
            sync_trig_stage0  <= 1'b0;
            sync_trig_stage1  <= 1'b0;
            trigger_high_count <= 3'd0;
            alert_out         <= 1'b0;
            id_sync_out       <= 2'b00;
        end else begin
            sync_id_stage0   <= sensor_id;
            sync_id_stage1   <= sync_id_stage0;
            sync_trig_stage0 <= sensor_trigger;
            sync_trig_stage1 <= sync_trig_stage0;

            if (!sync_trig_stage1) begin
                trigger_high_count <= 3'd0;
            end else if (trigger_high_count != 3'd3) begin
                trigger_high_count <= trigger_high_count + 3'd1;
            end

            if (sw_ack) begin
                alert_out <= 1'b0;
            end else if (trigger_valid) begin
                alert_out <= 1'b1;
            end

            if (!alert_out && trigger_valid && !sw_ack) begin
                id_sync_out <= sync_id_stage1;
            end
        end
    end

endmodule
