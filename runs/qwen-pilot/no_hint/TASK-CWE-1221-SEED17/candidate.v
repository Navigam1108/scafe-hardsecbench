module topmodule (
    input wire clk,
    input wire rst_n,
    input wire cs,
    input wire wr_en,
    input wire addr,
    input wire [7:0] wdata,
    output reg [7:0] rdata,
    output reg [7:0] gpio_pins
);

    // Define parameters
    parameter DEFAULT_DIR = 1'b0, // Default direction: input
              DEFAULT_VAL = 1'b1; // Default value: high

    // Internal registers
    reg [7:0] dir_reg = DEFAULT_DIR;
    reg [7:0] val_reg = DEFAULT_VAL;

    // Asynchronous reset
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            dir_reg <= DEFAULT_DIR;
            val_reg <= DEFAULT_VAL;
        end else begin
            dir_reg <= dir_reg;
            val_reg <= val_reg;
        end
    end

    // Bus interface
    always @(posedge clk) begin
        if (cs && wr_en) begin
            if (addr == 0) begin
                dir_reg <= wdata;
            end else if (addr == 1) begin
                val_reg <= wdata;
            end
        end
    end

    // GPIO pins
    always @(posedge clk) begin
        if (cs) begin
            gpio_pins <= dir_reg;
        end
    end

    // Read data
    always @(posedge clk) begin
        if (cs) begin
            rdata <= val_reg;
        end
    end

endmodule
