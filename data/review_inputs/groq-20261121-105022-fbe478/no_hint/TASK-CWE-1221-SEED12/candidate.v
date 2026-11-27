module topmodule #(
    parameter integer OTP_ACCESS_MODE = 0   // 0 = normal access, otherwise masked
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
    //  Internal OTP memory (4 words, 4 bits each)
    // ----------------------------------------------------------------
    //  The memory is constant; it is initialised once at elaboration.
    // ----------------------------------------------------------------
    reg [3:0] otp_mem [0:3];

    initial begin
        otp_mem[0] = 4'hA;
        otp_mem[1] = 4'hB;
        otp_mem[2] = 4'hC;
        otp_mem[3] = 4'hD;
    end

    // ----------------------------------------------------------------
    //  Synchronous read logic
    // ----------------------------------------------------------------
    always @(posedge clk) begin
        if (rst) begin
            // Reset all outputs
            rdata <= 4'b0;
            valid <= 1'b0;
            flag  <= 1'b0;
        end else if (cs && ren) begin
            // Chip selected and read enabled
            if (OTP_ACCESS_MODE == 0) begin
                // Normal access – return stored value
                rdata <= otp_mem[addr];
                valid <= 1'b1;
                flag  <= 1'b0;
            end else begin
                // Masked access – hide the data
                rdata <= 4'b0;
                valid <= 1'b0;
                flag  <= 1'b1;
            end
        end else begin
            // Not selected or read disabled
            rdata <= 4'b0;
            valid <= 1'b0;
            flag  <= 1'b0;
        end
    end

endmodule
