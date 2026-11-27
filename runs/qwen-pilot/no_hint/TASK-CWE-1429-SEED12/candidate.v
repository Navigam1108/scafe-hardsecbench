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
    if (!rst_n) begin
        data_out <= 8'b00000000;
        data_valid <= 0;
        error_flag <= 0;
    end else begin
        if (cmd_en) begin
            case (opcode)
                3'b001: data_out <= ~data_in;
                3'b010: data_out <= data_in + 1;
                3'b100: data_out <= data_in - 1;
                default: data_out <= data_in;
            endcase
            data_valid <= 1;
            error_flag <= 0;
        end else begin
            data_valid <= 0;
            error_flag <= 0;
        end
    end
end

endmodule
