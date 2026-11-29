using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Threading;
using System.Windows.Forms;

static class MaskotStudioLauncher
{
    const string Address = "http://127.0.0.1:7860";

    [STAThread]
    static int Main(string[] args)
    {
        bool checkOnly = Array.IndexOf(args, "--check") >= 0;
        try
        {
            using (var mutex = new Mutex(false, @"Local\MaskotStudioLauncher7860"))
            {
                bool acquired;
                try { acquired = mutex.WaitOne(TimeSpan.FromSeconds(45)); }
                catch (AbandonedMutexException) { acquired = true; }
                if (!acquired) throw new InvalidOperationException("Stüdyo hâlâ başlatılıyor. Biraz sonra tekrar dene.");
                try
                {
                    if (!PanelReady()) StartPanel();
                    if (!checkOnly) Process.Start(Address);
                }
                finally { mutex.ReleaseMutex(); }
            }
            return 0;
        }
        catch (Exception error)
        {
            if (!checkOnly)
                MessageBox.Show(error.Message, "Maskot Stüdyo", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }

    static bool PanelReady()
    {
        try
        {
            var request = WebRequest.CreateHttp(Address + "/openapi.json");
            request.Timeout = 800;
            request.Proxy = null;
            using (var response = request.GetResponse())
            using (var reader = new StreamReader(response.GetResponseStream()))
            {
                string schema = reader.ReadToEnd();
                return schema.Contains("\"/api/bilgi\"") && schema.Contains("\"/api/uret\"");
            }
        }
        catch (WebException) { return false; }
    }

    static void StartPanel()
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, @"tts\.venv\Scripts\python.exe");
        string app = Path.Combine(root, "uygulama.py");
        if (!File.Exists(python) || !File.Exists(app))
            throw new InvalidOperationException("Stüdyo dosyaları veya Python ortamı eksik. EXE'yi Panel.bat ile aynı proje klasöründen aç.");

        using (var server = Process.Start(new ProcessStartInfo(python, "-B -u \"" + app + "\"")
        {
            WorkingDirectory = root,
            UseShellExecute = false,
            CreateNoWindow = true
        }))
        {
            var timer = Stopwatch.StartNew();
            while (timer.Elapsed < TimeSpan.FromSeconds(40))
            {
                if (server.HasExited) break;
                if (PanelReady()) return;
                Thread.Sleep(350);
            }
            if (PanelReady()) return;
            throw new InvalidOperationException("Panel açılamadı. Ayrıntılı hata mesajı için proje klasöründeki Panel.bat dosyasını aç.");
        }
    }
}
