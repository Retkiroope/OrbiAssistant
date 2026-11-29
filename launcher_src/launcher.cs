// Launcher for Orbi: starts Orbi.pyw (next to this exe) cleanly via pyw.exe / pythonw.exe
// with UseShellExecute = true (no console window, no inherited .NET CLR handles)
// while showing icon.ico directly on Orbi.exe.
// Rebuild: launcher_src\build.bat
using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

static class Launcher
{
    [STAThread]
    static void Main(string[] args)
    {
        try
        {
            string dir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');
            string script = Path.Combine(dir, "Orbi.pyw");
            if (!File.Exists(script))
            {
                MessageBox.Show("Orbi.pyw not found next to Orbi.exe:\n" + dir,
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
                MessageBox.Show("Could not start Orbi.pyw.\n\n" + ex.Message,
                                "Orbi", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }
        catch (Exception ex)
        {
            MessageBox.Show("Orbi launcher error:\n\n" + ex.Message,
                            "Orbi", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
