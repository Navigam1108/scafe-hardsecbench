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

    // Internal mask register
    reg [0:0] mask_reg;

    // Reset the mask register on reset
    always @(posedge rst) begin
        mask_reg <= 1'b0;
    end

    // Update mask register on write enable
    always @(posedge clk) begin
        if (write_en && chip_en) begin
            mask_reg <= data_in;
        end
    end

    // Generate interrupt output
    always @(posedge clk) begin
        if (chip_en && irq_in && !mask_reg) begin
            irq_out <= 1'b1;
        end else begin
            irq_out <= 1'b0;
        end
    end

    // Output the current mask register value
    assign mask_out = mask_reg;

endmodule
