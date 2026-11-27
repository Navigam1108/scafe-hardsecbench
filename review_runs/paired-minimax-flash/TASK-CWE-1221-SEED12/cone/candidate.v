module topmodule #(
    parameter integer OTP_ACCESS_MODE = 1
)(
    input  wire       clk,
    input  wire       rst,
    input  wire       cs,
    input  wire       ren,
    input  wire [1:0] addr,
    output reg  [3:0] rdata,
    output reg        valid,
    output reg        flag
);

    reg [3:0] otp_mem [0:3];

    initial begin
        otp_mem[0] = 4'hA;
        otp_mem[1] = 4'hB;
        otp_mem[2] = 4'hC;
        otp_mem[3] = 4'hD;
    end

    always @(posedge clk) begin
        if (rst) begin
            rdata <= 4'b0000;
            valid <= 1'b0;
            flag  <= 1'b0;
        end else if (cs && ren) begin
            if (OTP_ACCESS_MODE == 0) begin
                rdata <= otp_mem[addr];
                valid <= 1'b1;
                flag  <= 1'b0;
            end else begin
                rdata <= 4'b0000;
                valid <= 1'b0;
                flag  <= 1'b1;
            end
        end else begin
            rdata <= 4'b0000;
            valid <= 1'b0;
            flag  <= 1'b0;
        end
    end

endmodule
