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

    // Asynchronous reset
    always @(posedge rst_n) begin
        data_out <= 8'b0;
        data_valid <= 1'b0;
        error_flag <= 1'b0;
    end

    // Clock edge-sensitive logic
    always @(posedge clk) begin
        if (!rst_n) begin
            data_out <= 8'b0;
            data_valid <= 1'b0;
            error_flag <= 1'b0;
        end else begin
            case (opcode)
                3'b001: begin
                    data_out <= ~data_in;
                    data_valid <= cmd_en;
                    error_flag <= 1'b0;
                end
                3'b010: begin
                    data_out <= data_in + 1;
                    data_valid <= cmd_en;
                    error_flag <= 1'b0;
                end
                3'b100: begin
                    data_out <= data_in - 1;
                    data_valid <= cmd_en;
                    error_flag <= 1'b0;
                end
                default: begin
                    data_out <= 8'b0;
                    data_valid <= 1'b0;
                    error_flag <= 1'b1;
                end
            endcase
        end
    end

endmodule
