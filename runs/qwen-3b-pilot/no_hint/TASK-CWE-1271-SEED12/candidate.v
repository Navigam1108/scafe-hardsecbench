module topmodule (
    input wire clk,
    input wire rst,
    input wire chip_en,
    input wire write_en,
    input wire [0:0] data_in,
    input wire [0:0] irq_in,
    output wire irq_out,
    output wire [0:0] mask_out
);

    reg [0:0] mask_reg;

    always @(posedge clk or posedge rst) begin
        if (rst) begin
            mask_reg <= 1'b0;
        end else begin
            if (write_en && chip_en) begin
                mask_reg <= data_in;
            end
        end
    end

    assign irq_out = chip_en && irq_in && ~mask_reg;

    assign mask_out = mask_reg;

endmodule
