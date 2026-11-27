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

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            exec_data  <= 64'd0;
            exec_valid <= 1'b0;
        end else begin
            exec_valid <= mem_valid;

            if (mem_valid) begin
                if (mem_secure && !cpu_priv)
                    exec_data <= 64'd0;
                else
                    exec_data <= mem_data;
            end
        end
    end

endmodule
