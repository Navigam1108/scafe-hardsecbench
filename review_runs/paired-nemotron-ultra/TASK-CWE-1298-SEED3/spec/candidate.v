module topmodule (
    input  wire        clk,          // System clock
    input  wire        async_rst_n,  // Active-low asynchronous reset
    input  wire        soft_reset,   // Active-high synchronous reset request

    output reg         core_rst_n,   // Active-low reset to core
    output reg         aux_rst_n,    // Active-low reset to auxiliary
    output wire        rst_active,   // Reset status (1 when core_rst_n == 0)
    output wire        sys_ready,    // System ready (1 when core_rst_n == 1)
    output wire [1:0]  debug_state   // Current internal state (2-bit)
);

    // ----------------------------------------------------------------
    // Reset Synchronizer (Reset Bridge) - 2-stage FF synchronizer
    // ----------------------------------------------------------------
    reg rst_sync1;
    reg rst_sync2;

    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            rst_sync1 <= 1'b0;
            rst_sync2 <= 1'b0;
        end else begin
            rst_sync1 <= ~soft_reset; // Drive 0 to assert, 1 to release
            rst_sync2 <= rst_sync1;
        end
    end

    // ----------------------------------------------------------------
    // Output Reset Generation
    // ----------------------------------------------------------------
    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            core_rst_n <= 1'b0;
            aux_rst_n  <= 1'b0;
        end else begin
            core_rst_n <= rst_sync2;
            aux_rst_n  <= rst_sync2;
        end
    end

    // ----------------------------------------------------------------
    // Internal State Machine for Debug / Status
    // ----------------------------------------------------------------
    // 2'b00 : ASYNC_RESET (async_rst_n active)
    // 2'b01 : SYNC_RESET_ASSERTED (soft_reset active, propagating)
    // 2'b10 : SYSTEM_READY (reset released)
    // 2'b11 : Reserved
    // ----------------------------------------------------------------
    reg [1:0] state;

    always @(posedge clk or negedge async_rst_n) begin
        if (!async_rst_n) begin
            state <= 2'b00;
        end else begin
            if (!rst_sync2)
                state <= 2'b01;
            else
                state <= 2'b10;
        end
    end

    // ----------------------------------------------------------------
    // Status Outputs
    // ----------------------------------------------------------------
    assign rst_active  = ~core_rst_n;
    assign sys_ready   =  core_rst_n;
    assign debug_state = state;

endmodule
