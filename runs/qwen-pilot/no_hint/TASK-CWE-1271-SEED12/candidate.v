module topmodule (
    input wire clk,
    input wire rst,
    input wire chip_en,
    input wire write_en,
    input wire data_in,
    input wire irq_in,
    output reg irq_out,
    output reg mask_out
);

reg [1:0] mask_reg;

always @(posedge clk or posedge rst) begin
    if (rst) begin
        mask_reg <= 2'b00;
    end else if (chip_en && write_en) begin
        mask_reg <= data_in;
    end
end

always @(posedge clk or posedge rst) begin
    if (rst) begin
        irq_out <= 1'b0;
    end else if (chip_en && irq_in && mask_reg == 2'b00) begin
        irq_out <= 1'b1;
    end else begin
        irq_out <= 1'b0;
    end
end

always @(posedge clk or posedge rst) begin
    if (rst) begin
        mask_out <= mask_reg;
    end else begin
        mask_out <= mask_reg;
    end
end

endmodule
