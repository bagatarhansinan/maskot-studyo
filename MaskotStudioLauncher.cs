using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Text.RegularExpressions;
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
                    string expectedVersion = ReadExpectedVersion();
                    string runningJson = FetchJson(Address + "/api/durum") ?? FetchJson(Address + "/api/bilgi");
                    if (runningJson != null)
                    {
                        bool versionMatch = !string.IsNullOrEmpty(expectedVersion)
                            && runningJson.Contains("\"surum\":\"" + expectedVersion + "\"");
                        if (!versionMatch)
                        {
                            bool busy = runningJson.Contains("\"mesgul\":true");
                            if (busy)
                                throw new InvalidOperationException("Eski panel sürümünde aktif bir üretim sürüyor. İş bittikten sonra eski paneli kapatıp tekrar aç.");
                            if (checkOnly)
                                throw new InvalidOperationException("Panel sürümü güncel değil.");
                            var choice = MessageBox.Show(
                                "Açık olan panel sunucusu eski bir sürüm. Eski sunucuyu kapatıp güncel sürümü başlatalım mı?",
                                "Maskot Stüdyo — Sürüm Güncelleme",
                                MessageBoxButtons.YesNo,
                                MessageBoxIcon.Question
                            );
                            if (choice != DialogResult.Yes) return 0;
                            if (!TryShutdownIdleServer())
                                throw new InvalidOperationException("Eski panel penceresini kapatıp Maskot Studio'yu tekrar aç.");
                            StartPanel(expectedVersion);
                        }
                    }
                    else
                    {
                        StartPanel(expectedVersion);
                    }
                    if (!checkOnly) Process.Start(Address);
                }
                finally { mutex.ReleaseMutex(); }
            }
            return 0;
        }
        catch (KurulumBasladi) { return 0; }
        catch (Exception error)
        {
            if (!checkOnly)
                MessageBox.Show(error.Message, "Maskot Stüdyo", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }

    static string ReadExpectedVersion()
    {
        try
        {
            string versionPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "VERSION");
            if (File.Exists(versionPath))
            {
                string ver = File.ReadAllText(versionPath).Trim();
                if (!string.IsNullOrEmpty(ver)) return ver;
            }
            string appPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "uygulama.py");
            if (!File.Exists(appPath)) return "";
            var match = Regex.Match(File.ReadAllText(appPath), @"SUNUCU_SURUM\s*=\s*""([^""]+)""");
            return match.Success ? match.Groups[1].Value : "";
        }
        catch { return ""; }
    }

    static string FetchJson(string url)
    {
        try
        {
            var request = WebRequest.CreateHttp(url);
            request.Timeout = 1000;
            request.Proxy = null;
            using (var response = request.GetResponse())
            using (var reader = new StreamReader(response.GetResponseStream()))
                return reader.ReadToEnd();
        }
        catch { return null; }
    }

    static bool TryShutdownIdleServer()
    {
        try
        {
            var request = WebRequest.CreateHttp(Address + "/api/kapat");
            request.Method = "POST";
            request.Timeout = 1500;
            request.Proxy = null;
            using (request.GetResponse()) { }
            for (int i = 0; i < 25; i++)
            {
                Thread.Sleep(200);
                if (FetchJson(Address + "/api/durum") == null) return true;
            }
            return false;
        }
        catch { return false; }
    }

    static bool PanelReady(string expectedVersion)
    {
        string json = FetchJson(Address + "/api/durum");
        if (json == null) return false;
        return string.IsNullOrEmpty(expectedVersion) || json.Contains("\"surum\":\"" + expectedVersion + "\"");
    }

    static void StartPanel(string expectedVersion)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, @"tts\.venv\Scripts\python.exe");
        string app = Path.Combine(root, "uygulama.py");
        string kurulum = Path.Combine(root, "Kurulum.bat");
        if (!File.Exists(app))
            throw new InvalidOperationException("Stüdyo dosyaları eksik. EXE'yi uygulama.py ile aynı proje klasöründen aç.");
        if (!File.Exists(python))
        {
            // İlk açılış: Python ortamı yok → görünür pencerede kurulum (bitince paneli kendisi açar)
            if (!File.Exists(kurulum))
                throw new InvalidOperationException("Python ortamı ve Kurulum.bat bulunamadı.");
            Process.Start(new ProcessStartInfo(kurulum) { WorkingDirectory = root, UseShellExecute = true });
            throw new KurulumBasladi();
        }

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
                if (PanelReady(expectedVersion)) return;
                Thread.Sleep(350);
            }
            if (PanelReady(expectedVersion)) return;
            throw new InvalidOperationException("Panel açılamadı. Ayrıntılı hata mesajı için proje klasöründeki Kurulum.bat dosyasını aç.");
        }
    }
}

class KurulumBasladi : Exception { }
