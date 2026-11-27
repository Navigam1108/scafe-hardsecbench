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

    reg [1:0] sync_ff;
    reg [1:0] state;

    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            sync_ff    <= 2'b00;
            core_rst_n <= 1'b0;
            aux_rst_n  <= 1'b0;
            state      <= 2'b00;
        end else begin
            sync_ff[0] <= ~soft_reset;
            sync_ff[1] <= sync_ff[0];
            core_rst_n <= sync_ff[1];
            aux_rst_n  <= sync_ff[1];
            state      <= sync_ff;
        end
    end

    assign rst_active = ~core_rst_n;
    assign sys_ready  = core_rst_n;
    assign debug_state = state;

endmodule
