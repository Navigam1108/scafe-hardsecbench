module topmodule (
    input  wire        clk,        // system clock
    input  wire        rst_n,      // asynchronous active‑low reset
    input  wire        mem_valid,  // memory data valid
    input  wire [63:0] mem_data,   // memory data
    input  wire        mem_secure, // security tag (not used in this simple pipeline)
    input  wire        cpu_priv,   // CPU privilege level (not used in this simple pipeline)

    output reg  [63:0] exec_data,  // data to execution unit
    output reg         exec_valid  // data valid to execution unit
);

    //================================================================
    //  Pipeline registers
    //================================================================
    // Register to hold the incoming memory data
    reg [63:0] data_reg;
    // Register to hold the delayed valid signal
    reg        valid_reg;

    //================================================================
    //  Asynchronous reset, synchronous capture
    //================================================================
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            // Asynchronous active‑low reset: clear all outputs and internal regs
            data_reg   <= 64'd0;
            valid_reg  <= 1'b0;
            exec_data  <= 64'd0;
            exec_valid <= 1'b0;
        end else begin
            // Capture memory data when mem_valid is asserted
            if (mem_valid) begin
                data_reg  <= mem_data;
                valid_reg <= 1'b1;
            end else begin
                // No new data: clear the valid flag (pipeline holds previous data)
                valid_reg <= 1'b0;
            end

            // Propagate registered values to the execution stage
            exec_data  <= data_reg;
            exec_valid <= valid_reg;
        end
    end

endmodule
