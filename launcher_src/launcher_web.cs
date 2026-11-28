// Small launcher for OrbiWeb: starts OrbiWeb.pyw (next to this exe) with pythonw,
// so there is no console window and Windows shows the Orbi icon directly on the exe.
// Code changes in the .py files or web/dist apply without rebuilding this exe.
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
        string dir = AppDomain.CurrentDomain.BaseDirectory;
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

        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string[] candidates = {
            Path.Combine(local, @"Programs\Python\Python311\pythonw.exe"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "pyw.exe"),
            "pythonw.exe",   // anything on PATH
        };

        foreach (string exe in candidates)
        {
            if (Path.IsPathRooted(exe) && !File.Exists(exe))
                continue;
            try
            {
                var psi = new ProcessStartInfo(exe, launchArgs);
                psi.WorkingDirectory = dir;
                psi.UseShellExecute = false;
                Process.Start(psi);
                return;
            }
            catch (Exception) { }
        }
        MessageBox.Show("Could not find pythonw.exe. Is Python installed?",
                        "Orbi", MessageBoxButtons.OK, MessageBoxIcon.Error);
    }
}
