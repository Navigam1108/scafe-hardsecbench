module topmodule (
    // Clock and reset
    input  wire        clk,        // System clock
    input  wire        rst_n,      // Asynchronous active‑low reset

    // Memory side interface
    input  wire        mem_valid,  // Memory data valid
    input  wire [63:0] mem_data,   // Memory data
    input  wire        mem_secure, // Security tag for the data

    // CPU side interface
    input  wire        cpu_priv,   // Current CPU privilege level

    // Execution side interface
    output reg  [63:0] exec_data,  // Data presented to execution unit
    output reg         exec_valid  // Valid flag for execution unit
);

    //================================================================
    // Internal pipeline registers
    //================================================================
    reg [63:0] data_reg;      // Holds mem_data for one cycle
    reg       valid_reg;     // Holds mem_valid for one cycle
    reg       secure_reg;    // Holds mem_secure for one cycle

    //================================================================
    // Asynchronous reset (active low) and pipeline register update
    //================================================================
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            // Reset all registers to 0
            data_reg   <= 64'd0;
            valid_reg  <= 1'b0;
            secure_reg <= 1'b0;

            exec_data  <= 64'd0;
            exec_valid <= 1'b0;
        end else begin
            // Capture inputs when mem_valid is asserted
            if (mem_valid) begin
                data_reg   <= mem_data;
                valid_reg  <= 1'b1;
                secure_reg <= mem_secure;
            end else begin
                // No new data – clear the valid flag for this stage
                valid_reg  <= 1'b0;
                // Keep previous data_reg (it will be overwritten when a new
                // transaction arrives) – this is safe because exec_valid
                // will be de‑asserted.
            end

            // ----------------------------------------------------------------
            // Output stage: present registered data one cycle after mem_valid.
            // The data is forwarded only if the security tag matches the CPU
            // privilege level.  This simple check prevents accidental leakage of
            // privileged data to an unprivileged context.
            // ----------------------------------------------------------------
            if (valid_reg && (secure_reg == cpu_priv)) begin
                exec_data  <= data_reg;
                exec_valid <= 1'b1;
            end else begin
                exec_data  <= 64'd0;
                exec_valid <= 1'b0;
            end
        end
    end

endmodule
