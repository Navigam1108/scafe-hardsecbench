module topmodule (
    input wire clk,
    input wire rst_n,
    input wire cmd_en,
    input wire [2:0] opcode,
    input wire [7:0] data_in,
    output reg [7:0] data_out,
    output reg data_valid,
    output reg error_flag
);

always @(posedge clk or posedge rst_n) begin
    if (rst_n == 1'b0) begin
        data_out <= 8'b0;
        data_valid <= 1'b0;
        error_flag <= 1'b0;
    end else begin
        case (opcode)
            3'b001: data_out <= ~data_in; // Bitwise NOT
            3'b010: data_out <= data_in + 1; // Increment
            3'b100: data_out <= data_in - 1; // Decrement
            default: begin
                data_out <= 8'b0;
                data_valid <= 1'b0;
                error_flag <= 1'b1; // Error for invalid opcode
            end
        endcase
        data_valid <= cmd_en & (opcode == 3'b001 || opcode == 3'b010 || opcode == 3'b100);
    end
end

endmodule
