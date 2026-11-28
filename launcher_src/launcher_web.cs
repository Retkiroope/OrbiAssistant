// Small launcher for OrbiWeb: starts OrbiWeb.pyw (next to this exe) cleanly via ShellExecute / pyw.exe / pythonw.exe,
// so it runs identically to double-clicking OrbiWeb.pyw (no console window, no inherited .NET CLR handles)
// while showing the Orbi icon directly on OrbiWeb.exe.
// Rebuild: launcher_src\build.bat
using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

static class LauncherWeb
{
    [STAThread]
    static void Main(string[] args)
    {
        try
        {
            string dir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');
            string script = Path.Combine(dir, "OrbiWeb.pyw");
            if (!File.Exists(script))
            {
                MessageBox.Show("OrbiWeb.pyw not found next to the launcher:\n" + dir,
                                "Orbi", MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }

            var argBuilder = new StringBuilder();
            argBuilder.Append("\"").Append(script).Append("\"");
            if (args != null)
            {
                foreach (string a in args)
                {
                    if (!string.IsNullOrEmpty(a))
                        argBuilder.Append(" \"").Append(a.Replace("\"", "\\\"")).Append("\"");
                }
            }
            string launchArgs = argBuilder.ToString();

            // Prefer pyw.exe (exact same launcher Windows uses when double-clicking .pyw),
            // then explicit Python 3.11 pythonw.exe, then PATH pythonw.exe.
            // UseShellExecute = true gives the child a clean detached environment with no inherited .NET CLR state.
            string winDir = Environment.GetFolderPath(Environment.SpecialFolder.Windows);
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string[] candidates = {
                Path.Combine(winDir, "pyw.exe"),
                Path.Combine(local, @"Programs\Python\Python311\pythonw.exe"),
                "pythonw.exe",
            };

            foreach (string exe in candidates)
            {
                if (Path.IsPathRooted(exe) && !File.Exists(exe))
                    continue;
                try
                {
                    var psi = new ProcessStartInfo(exe, launchArgs);
                    psi.WorkingDirectory = dir;
                    psi.UseShellExecute = true;
                    Process.Start(psi);
                    return;
                }
                catch (Exception) { }
            }

            // Final fallback: ask Windows Shell to open OrbiWeb.pyw directly (same as double-clicking it)
            try
            {
                var psi = new ProcessStartInfo(script);
                psi.WorkingDirectory = dir;
                psi.UseShellExecute = true;
                Process.Start(psi);
                return;
            }
            catch (Exception ex)
            {
                MessageBox.Show("Could not start OrbiWeb.pyw.\n\n" + ex.Message,
                                "Orbi", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }
        catch (Exception ex)
        {
            MessageBox.Show("OrbiWeb launcher error:\n\n" + ex.Message,
                            "Orbi", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
