module topmodule (
    input  wire        clk,          // System clock
    input  wire        async_rst_n,  // Active‑low asynchronous reset
    input  wire        soft_reset,   // Active‑high synchronous reset request

    output reg         core_rst_n,   // Active‑low reset to core logic
    output reg         aux_rst_n,    // Active‑low reset to auxiliary peripherals
    output wire        rst_active,   // Reset status (high when reset asserted)
    output wire        sys_ready,    // System ready status (high when not in reset)
    output wire [1:0]  debug_state   // 2‑bit internal state for debug
);

    // ----------------------------------------------------------------
    // Internal 2‑bit state vector
    //   state[1] : captures the current soft_reset request
    //   state[0] : captures the current core reset status (inverse of core_rst_n)
    // ----------------------------------------------------------------
    reg [1:0] state;

    // ----------------------------------------------------------------
    // Asynchronous reset handling for core_rst_n and aux_rst_n
    // ----------------------------------------------------------------
    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            core_rst_n <= 1'b0;   // Assert reset immediately
            aux_rst_n  <= 1'b0;
        end else begin
            if (soft_reset) begin
                core_rst_n <= 1'b0;   // Synchronous reset request asserted
                aux_rst_n  <= 1'b0;
            end else begin
                core_rst_n <= 1'b1;   // De‑assert reset
                aux_rst_n  <= 1'b1;
            end
        end
    end

    // ----------------------------------------------------------------
    // Synchronous state update (debug information)
    // ----------------------------------------------------------------
    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            state <= 2'b00;
        end else begin
            // Capture soft_reset and the current reset status
            state[1] <= soft_reset;
            state[0] <= ~core_rst_n;   // 1 when core is in reset
        end
    end

    // ----------------------------------------------------------------
    // Output combinatorial assignments
    // ----------------------------------------------------------------
    assign rst_active = ~core_rst_n;   // High when core reset is asserted
    assign sys_ready  =  core_rst_n;   // High when core is out of reset
    assign debug_state = state;        // Expose internal state

endmodule
