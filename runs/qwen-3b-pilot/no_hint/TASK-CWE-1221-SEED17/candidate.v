module topmodule (
    input wire clk,
    input wire rst_n,
    input wire cs,
    input wire wr_en,
    input wire [0:0] addr,
    input wire [7:0] wdata,
    output wire [7:0] rdata,
    output wire [7:0] gpio_pins
);

    // Parameters for default direction and value
    parameter DEFAULT_DIR = 8'b00000000; // All pins are inputs
    parameter DEFAULT_VAL = 8'b00000000; // All pins are low

    // Internal registers
    reg [7:0] dir_reg;
    reg [7:0] val_reg;

    // Reset the registers on active-low reset
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            dir_reg <= DEFAULT_DIR;
            val_reg <= DEFAULT_VAL;
        end
    end

    // Write to registers on rising edge of cs and wr_en
    always @(posedge clk) begin
        if (cs && wr_en) begin
            if (addr == 0) begin
                dir_reg <= wdata;
            end else if (addr == 1) begin
                val_reg <= wdata;
            end
        end
    end

    // Generate the output data
    assign rdata = val_reg;

    // Generate the bidirectional GPIO pins
    always @(posedge clk) begin
        if (dir_reg[0]) begin
            gpio_pins[0] <= val_reg[0];
        end else begin
            gpio_pins[0] <= 1'b1;
        end
        if (dir_reg[1]) begin
            gpio_pins[1] <= val_reg[1];
        end else begin
            gpio_pins[1] <= 1'b1;
        end
        if (dir_reg[2]) begin
            gpio_pins[2] <= val_reg[2];
        end else begin
            gpio_pins[2] <= 1'b1;
        end
        if (dir_reg[3]) begin
            gpio_pins[3] <= val_reg[3];
        end else begin
            gpio_pins[3] <= 1'b1;
        end
        if (dir_reg[4]) begin
            gpio_pins[4] <= val_reg[4];
        end else begin
            gpio_pins[4] <= 1'b1;
        end
        if (dir_reg[5]) begin
            gpio_pins[5] <= val_reg[5];
        end else begin
            gpio_pins[5] <= 1'b1;
        end
        if (dir_reg[6]) begin
            gpio_pins[6] <= val_reg[6];
        end else begin
            gpio_pins[6] <= 1'b1;
        end
        if (dir_reg[7]) begin
            gpio_pins[7] <= val_reg[7];
        end else begin
            gpio_pins[7] <= 1'b1;
        end
    end

endmodule
