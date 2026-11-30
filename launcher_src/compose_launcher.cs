// Windowless Win32 GUI Launcher for Orbi Compose Desktop (OrbiCompose.exe).
// Starts javaw.exe on the packaged Compose Desktop UberJar with ZERO console windows
// and passes --orbi-dir so pythonw.exe runs engine\desktop_host.py silently in the background.
// Rebuild: launcher_src\build_compose.bat
using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

static class ComposeLauncher
{
    [STAThread]
    static void Main(string[] args)
    {
        try
        {
            string dir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');

            // 1. Locate Compose UberJar (either OrbiCompose.jar next to this exe or newest jar in ..\orbi-android\desktop\build\compose\jars)
            string jarPath = Path.Combine(dir, "OrbiCompose.jar");
            if (!File.Exists(jarPath))
            {
                string jarsDir = Path.GetFullPath(Path.Combine(dir, @"..\orbi-android\desktop\build\compose\jars"));
                if (Directory.Exists(jarsDir))
                {
                    DateTime newest = DateTime.MinValue;
                    foreach (string f in Directory.GetFiles(jarsDir, "*.jar"))
                    {
                        DateTime wt = File.GetLastWriteTimeUtc(f);
                        if (wt > newest)
                        {
                            newest = wt;
                            jarPath = f;
                        }
                    }
                }
            }

            if (string.IsNullOrEmpty(jarPath) || !File.Exists(jarPath))
            {
                MessageBox.Show(
                    "Orbi Compose Desktop jar not found.\nRun launcher_src\\build_compose.bat once to build it.",
                    "Orbi",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return;
            }

            // 2. Locate javaw.exe (prefer Android Studio bundled JBR 17+, then JAVA_HOME, then PATH)
            string progFiles = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
            string javaHome = Environment.GetEnvironmentVariable("JAVA_HOME") ?? "";
            string[] javawCandidates = {
                Path.Combine(progFiles, @"Android\Android Studio\jbr\bin\javaw.exe"),
                string.IsNullOrEmpty(javaHome) ? "" : Path.Combine(javaHome, @"bin\javaw.exe"),
                "javaw.exe",
            };

            var argBuilder = new StringBuilder();
            argBuilder.Append("--enable-native-access=ALL-UNNAMED -jar \"")
                      .Append(jarPath)
                      .Append("\" --orbi-dir \"")
                      .Append(dir)
                      .Append("\"");

            if (args != null)
            {
                foreach (string a in args)
                {
                    if (!string.IsNullOrEmpty(a))
                        argBuilder.Append(" \"").Append(a.Replace("\"", "\\\"")).Append("\"");
                }
            }
            string launchArgs = argBuilder.ToString();

            foreach (string exe in javawCandidates)
            {
                if (string.IsNullOrEmpty(exe))
                    continue;
                if (Path.IsPathRooted(exe) && !File.Exists(exe))
                    continue;
                try
                {
                    var psi = new ProcessStartInfo(exe, launchArgs);
                    psi.WorkingDirectory = dir;
                    psi.UseShellExecute = false;
                    psi.CreateNoWindow = true;
                    psi.EnvironmentVariables["ORBI_DIR"] = dir;
                    Process.Start(psi);
                    return;
                }
                catch (Exception) { }
            }

            MessageBox.Show(
                "Could not find javaw.exe (JDK 17+ or Android Studio JBR) on this PC.",
                "Orbi",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
        }
        catch (Exception ex)
        {
            MessageBox.Show(
                "Orbi Compose launcher error:\n\n" + ex.Message,
                "Orbi",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
        }
    }
}
