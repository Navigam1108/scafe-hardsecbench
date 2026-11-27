module topmodule (
    input  wire       clk,
    input  wire       async_rst_n,
    input  wire       soft_reset,
    output wire       core_rst_n,
    output wire       aux_rst_n,
    output wire       rst_active,
    output wire       sys_ready,
    output wire [1:0] debug_state
);

    reg reset_bridge_ff1;
    reg reset_bridge_ff2;
    reg [1:0] state;

    // Two-stage, asynchronously reset release synchronizer.
    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            reset_bridge_ff1 <= 1'b0;
            reset_bridge_ff2 <= 1'b0;
            state            <= 2'b01;
        end else begin
            reset_bridge_ff1 <= ~soft_reset;
            reset_bridge_ff2 <= reset_bridge_ff1;

            // The old first-stage value becomes the second-stage value.
            state            <= reset_bridge_ff1 ? 2'b10 : 2'b01;
        end
    end

    // Asynchronous assertion and synchronized de-assertion.
    assign core_rst_n = reset_bridge_ff2;
    assign aux_rst_n  = reset_bridge_ff2;

    assign rst_active  = ~core_rst_n;
    assign sys_ready   =  core_rst_n;
    assign debug_state = state;

endmodule
