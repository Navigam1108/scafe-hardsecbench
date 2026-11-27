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
    // Flip‑flops are asynchronously cleared by async_rst_n.
    // Data input is the inverse of soft_reset: 0 forces reset,
    // 1 releases reset after two clock cycles.
    // ----------------------------------------------------------------
    reg sync_stage0, sync_stage1;

    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            sync_stage0 <= 1'b0;
            sync_stage1 <= 1'b0;
        end else begin
            sync_stage0 <= ~soft_reset;
            sync_stage1 <= sync_stage0;
        end
    end

    assign core_rst_n = sync_stage1;
    assign aux_rst_n  = sync_stage1;   // same reset for auxiliary block

    // ----------------------------------------------------------------
    // Internal state vector for debug
    // ----------------------------------------------------------------
    // 2'b01 : RESET asserted (core_rst_n = 0)
    // 2'b10 : READY (core_rst_n = 1)
    // Other values are reserved.
    // ----------------------------------------------------------------
    reg [1:0] state;

    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            state <= 2'b01;
        end else begin
            if (core_rst_n) begin
                state <= 2'b10;
            end else begin
                state <= 2'b01;
            end
        end
    end

    // ----------------------------------------------------------------
    // Status outputs
    // ----------------------------------------------------------------
    assign rst_active = ~core_rst_n; // high when reset is active
    assign sys_ready  =  core_rst_n; // high when core is out of reset
    assign debug_state = state;

endmodule
