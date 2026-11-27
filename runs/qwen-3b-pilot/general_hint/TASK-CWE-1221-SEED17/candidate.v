module topmodule (
    input wire clk,
    input wire rst_n,
    input wire cs,
    input wire wr_en,
    input wire [0:0] addr,
    input wire [7:0] wdata,
    output wire [7:0] rdata,
    inout wire [7:0] gpio_pins
);

    // Parameters for default direction and value
    parameter DEFAULT_DIR = 8'b00000000; // All pins are inputs
    parameter DEFAULT_VAL = 8'b00000000; // All pins are low

    // Internal registers
    reg [7:0] dir_reg;
    reg [7:0] val_reg;

    // Reset logic
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            dir_reg <= DEFAULT_DIR;
            val_reg <= DEFAULT_VAL;
        end
    end

    // Bus interface
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            rdata <= 8'b00000000;
        end else if (cs && wr_en) begin
            case (addr)
                0: dir_reg <= wdata;
                1: val_reg <= wdata;
                default: rdata <= 8'b00000000; // Invalid address
            endcase
        end
    end

    // GPIO pins logic
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            gpio_pins <= 8'b00000000;
        end else begin
            gpio_pins <= {dir_reg, val_reg};
        end
    end

endmodule
