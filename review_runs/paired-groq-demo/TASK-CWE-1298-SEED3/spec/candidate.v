module topmodule (
    input  wire        clk,          // System clock
    input  wire        async_rst_n,  // Active‑low asynchronous reset
    input  wire        soft_reset,   // Active‑high synchronous reset request

    output wire        core_rst_n,   // Active‑low reset to core
    output wire        aux_rst_n,    // Active‑low reset to auxiliary
    output wire        rst_active,   // Reset status (1 when core_rst_n == 0)
    output wire        sys_ready,    // System ready (1 when core_rst_n == 1)
    output wire [1:0]  debug_state   // Current internal state (2‑bit)
);

    // ----------------------------------------------------------------
    // 2‑stage synchronizer (reset bridge)
    // ----------------------------------------------------------------
    // Async reset forces both stages to 0, which asserts core_rst_n.
    // Data input is ~soft_reset so that a soft reset request shifts in 0
    // (keep reset asserted) and a de‑assert request shifts in 1.
    // ----------------------------------------------------------------
    reg sync_stage0;
    reg sync_stage1;

    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            sync_stage0 <= 1'b0;
            sync_stage1 <= 1'b0;
        end else begin
            sync_stage0 <= ~soft_reset;
            sync_stage1 <= sync_stage0;
        end
    end

    // Core and auxiliary resets are the synchronized output (active‑low)
    assign core_rst_n = sync_stage1;
    assign aux_rst_n  = sync_stage1;

    // ----------------------------------------------------------------
    // Status outputs
    // ----------------------------------------------------------------
    assign rst_active = ~core_rst_n; // high when reset is asserted
    assign sys_ready  =  core_rst_n; // high when core is out of reset

    // ----------------------------------------------------------------
    // Debug state (simple encoding of reset status)
    // 2'b00 : async reset asserted
    // 2'b01 : soft reset asserted
    // 2'b10 : system ready
    // 2'b11 : reserved
    // ----------------------------------------------------------------
    reg [1:0] state;
    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            state <= 2'b00;
        end else if (soft_reset) begin
            state <= 2'b01;
        end else begin
            state <= 2'b10;
        end
    end
    assign debug_state = state;

endmodule
