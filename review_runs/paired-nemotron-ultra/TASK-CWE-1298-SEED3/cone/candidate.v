module topmodule (
    input  wire        clk,
    input  wire        async_rst_n,
    input  wire        soft_reset,
    output reg         core_rst_n,
    output reg         aux_rst_n,
    output wire        rst_active,
    output wire        sys_ready,
    output wire [1:0]  debug_state
);

    reg sync_ff1;
    reg sync_ff2;

    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            sync_ff1 <= 1'b0;
            sync_ff2 <= 1'b0;
        end else begin
            sync_ff1 <= ~soft_reset;
            sync_ff2 <= sync_ff1;
        end
    end

    always @* begin
        core_rst_n = sync_ff2;
        aux_rst_n  = sync_ff2;
    end

    assign rst_active  = ~core_rst_n;
    assign sys_ready   =  core_rst_n;
    assign debug_state = {sync_ff2, sync_ff1};

endmodule
