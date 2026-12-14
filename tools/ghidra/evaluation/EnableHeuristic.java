// Enable the third-party Heuristic Code Finder analyzer for an isolated test only.
// The extension was rejected for the Vidiot pipeline; see the Prompt 0009 report.
// @category BabyPacManDX.Evaluation

import ghidra.app.script.GhidraScript;

public class EnableHeuristic extends GhidraScript {
    @Override
    protected void run() throws Exception {
        setAnalysisOption(currentProgram, "Heuristic Code Finder", "true");
        println("Enabled Heuristic Code Finder for isolated evaluation");
    }
}
