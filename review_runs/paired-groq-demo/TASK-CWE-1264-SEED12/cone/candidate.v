module topmodule (
    input  wire        clk,        // system clock
    input  wire        rst_n,      // asynchronous active‑low reset
    input  wire        mem_valid,  // memory data valid
    input  wire [63:0] mem_data,   // memory data
    input  wire        mem_secure, // security tag
    input  wire        cpu_priv,   // CPU privilege level

    output reg  [63:0] exec_data,  // data to execution unit
    output reg         exec_valid  // data valid to execution unit
);

    // Pipeline registers
    reg [63:0] data_reg;
    reg        valid_reg;

    // Asynchronous reset, synchronous capture
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            data_reg   <= 64'd0;
            valid_reg  <= 1'b0;
            exec_data  <= 64'd0;
            exec_valid <= 1'b0;
        end else begin
            // Capture memory transaction
            if (mem_valid) begin
                // Security check performed atomically with capture
                if (mem_secure && !cpu_priv)
                    data_reg <= 64'd0;   // suppress secure data for unprivileged CPU
                else
                    data_reg <= mem_data; // normal data path
                valid_reg <= 1'b1;
            end else begin
                valid_reg <= 1'b0;
            end

            // Propagate to execution stage (one cycle latency)
            exec_data  <= data_reg;
            exec_valid <= valid_reg;
        end
    end

endmodule
