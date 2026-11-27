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
    reg        secure_violation_reg;

    // Asynchronous active‑low reset, synchronous capture
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            data_reg            <= 64'd0;
            valid_reg           <= 1'b0;
            secure_violation_reg<= 1'b0;
            exec_data           <= 64'd0;
            exec_valid          <= 1'b0;
        end else begin
            // Capture inputs when mem_valid is asserted
            if (mem_valid) begin
                data_reg            <= mem_data;
                valid_reg           <= 1'b1;
                // Security check performed atomically with capture
                secure_violation_reg<= mem_secure && !cpu_priv;
            end else begin
                // No new transaction
                valid_reg           <= 1'b0;
                secure_violation_reg<= 1'b0;
            end

            // Output registered values to execution stage
            exec_data  <= secure_violation_reg ? 64'd0 : data_reg;
            exec_valid <= valid_reg;
        end
    end

endmodule
