module topmodule (
    input  wire        clk,          // System clock
    input  wire        async_rst_n,  // Active‑low asynchronous reset
    input  wire        soft_reset,   // Active‑high synchronous reset request

    output reg         core_rst_n,   // Active‑low reset to core
    output reg         aux_rst_n,    // Active‑low reset to auxiliary
    output wire        rst_active,   // Reset status (1 when core_rst_n == 0)
    output wire        sys_ready,    // System ready (1 when core_rst_n == 1)
    output wire [1:0]  debug_state   // Current internal state (2‑bit)
);

    // ----------------------------------------------------------------
    // Internal state encoding
    // ----------------------------------------------------------------
    // 2'b00 : IDLE (no reset asserted)
    // 2'b01 : RESET asserted (core_rst_n = 0)
    // 2'b10 : READY  (core_rst_n = 1)
    // 2'b11 : Reserved
    // ----------------------------------------------------------------
    reg [1:0] state;

    // Asynchronous reset handling
    // All registers are forced to the reset condition when async_rst_n is low.
    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            core_rst_n <= 1'b0;   // assert reset (active low)
            aux_rst_n  <= 1'b0;   // assert reset (active low)
            state      <= 2'b01;  // indicate RESET state
        end else begin
            // Synchronous behavior when async_rst_n is de‑asserted
            if (soft_reset) begin
                core_rst_n <= 1'b0;   // assert reset
                aux_rst_n  <= 1'b0;   // assert reset
                state      <= 2'b01;  // RESET state
            end else begin
                core_rst_n <= 1'b1;   // de‑assert reset
                aux_rst_n  <= 1'b1;   // de‑assert reset
                state      <= 2'b10;  // READY state
            end
        end
    end

    // ----------------------------------------------------------------
    // Status outputs
    // ----------------------------------------------------------------
    assign rst_active = ~core_rst_n; // high when reset is active
    assign sys_ready  =  core_rst_n; // high when core is out of reset
    assign debug_state = state;      // expose internal state for debug

endmodule
