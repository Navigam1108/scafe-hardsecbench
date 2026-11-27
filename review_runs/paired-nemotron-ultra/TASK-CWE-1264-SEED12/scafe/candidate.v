module topmodule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        mem_valid,
    input  wire [63:0] mem_data,
    input  wire        mem_secure,
    input  wire        cpu_priv,
    output reg  [63:0] exec_data,
    output reg         exec_valid
);

    reg [63:0] data_reg;
    reg        valid_reg;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            data_reg   <= 64'd0;
            valid_reg  <= 1'b0;
            exec_data  <= 64'd0;
            exec_valid <= 1'b0;
        end else begin
            if (mem_valid) begin
                if (mem_secure && !cpu_priv) begin
                    data_reg  <= 64'h0;
                end else begin
                    data_reg  <= mem_data;
                end
                valid_reg <= 1'b1;
            end else begin
                valid_reg <= 1'b0;
            end

            exec_data  <= data_reg;
            exec_valid <= valid_reg;
        end
    end

endmodule
