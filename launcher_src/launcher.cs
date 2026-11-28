// Small launcher for Orbi: starts Orbi.pyw (next to this exe) with pythonw,
// so there is no console window. Code changes in the .py files apply without
// rebuilding this exe.
// Rebuild: launcher_src\build.bat
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

static class Launcher
{
    [STAThread]
    static void Main()
    {
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string script = Path.Combine(dir, "Orbi.pyw");
        if (!File.Exists(script))
        {
            MessageBox.Show("Orbi.pyw not found next to the launcher:\n" + dir,
                            "Orbi", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return;
        }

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
                var psi = new ProcessStartInfo(exe, "\"" + script + "\"");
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
