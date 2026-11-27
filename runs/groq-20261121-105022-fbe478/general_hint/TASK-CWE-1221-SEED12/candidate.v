module topmodule #(
    parameter integer OTP_ACCESS_MODE = 0   // 0 = normal read, non‑zero = masked
)(
    input  wire        clk,    // system clock
    input  wire        rst,    // active‑high synchronous reset
    input  wire        cs,     // chip select (active high)
    input  wire        ren,    // read enable (active high)
    input  wire [1:0]  addr,   // address (2 bits for 4 locations)

    output reg  [3:0]  rdata,  // read data
    output reg         valid,  // data valid indicator
    output reg         flag    // masked‑access flag
);

    // ----------------------------------------------------------------
    //  Internal OTP memory (read‑only, pre‑initialized)
    // ----------------------------------------------------------------
    // The memory is defined as a constant array.  Synthesis tools will
    // infer a ROM or a set of registers with the given initial values.
    // ----------------------------------------------------------------
    reg [3:0] otp_mem [0:3];

    // Initialise the OTP contents at elaboration time.
    // Using an initial block is synthesizable for ROM inference in
    // most FPGA flows; for ASIC flows the tool will treat the values
    // as constant.
    initial begin
        otp_mem[0] = 4'hA;
        otp_mem[1] = 4'hB;
        otp_mem[2] = 4'hC;
        otp_mem[3] = 4'hD;
    end

    // ----------------------------------------------------------------
    //  Synchronous control logic
    // ----------------------------------------------------------------
    always @(posedge clk) begin
        if (rst) begin
            // Synchronous reset: clear all outputs
            rdata <= 4'b0;
            valid <= 1'b0;
            flag  <= 1'b0;
        end else begin
            // Default values when chip is not selected or read not enabled
            if (!cs || !ren) begin
                rdata <= 4'b0;
                valid <= 1'b0;
                flag  <= 1'b0;
            end else begin
                // cs && ren are asserted
                if (OTP_ACCESS_MODE == 0) begin
                    // Normal read mode
                    rdata <= otp_mem[addr];
                    valid <= 1'b1;
                    flag  <= 1'b0;
                end else begin
                    // Masked access – hide data and raise flag
                    rdata <= 4'b0;
                    valid <= 1'b0;
                    flag  <= 1'b1;
                end
            end
        end
    end

endmodule
