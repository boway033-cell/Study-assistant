using System;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net.Http;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyTitle("学习助手")]
[assembly: AssemblyProduct("学习助手")]
[assembly: AssemblyVersion("3.1.0.0")]
[assembly: AssemblyFileVersion("3.1.0.0")]
[assembly: AssemblyInformationalVersion("3.1.0")]

internal static class StudyAssistant
{
    internal const string Name = "学习助手";

    [STAThread]
    private static void Main(string[] arguments)
    {
        string uri = ReadArgument(arguments, "--uri");
        string route = DesktopLink.Parse(uri);
        if (arguments.Contains("--uri") && (arguments.Length != 2 || route == null)) return;
        using (var mutex = new Mutex(false, @"Local\StudyAssistant.Desktop"))
        using (var showWindow = new EventWaitHandle(false, EventResetMode.AutoReset, @"Local\StudyAssistant.ShowDesktop"))
        {
            bool primary;
            try { primary = mutex.WaitOne(0); }
            catch (AbandonedMutexException) { primary = true; }
            if (!primary)
            {
                showWindow.Set();
                if (route != null && !DesktopLink.Send(uri))
                    MessageBox.Show("当前学习助手窗口无法接收链接。请关闭旧窗口并重新打开链接。", Name);
                return;
            }
            try
            {
                Mutex setup;
                if (Mutex.TryOpenExisting(@"Local\StudyAssistant.Installing", out setup))
                {
                    setup.Dispose();
                    MessageBox.Show("学习助手正在安装或卸载，请稍后再打开。", Name);
                    return;
                }
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                var profile = DesktopProfile.Select(AppDomain.CurrentDomain.BaseDirectory,
                    ReadArgument(arguments, "--profile") ?? Environment.GetEnvironmentVariable("STUDY_ASSISTANT_DESKTOP_HOME"));
                if (profile == null) return;
                string workspace = ReadArgument(arguments, "--workspace");
                using (var window = new StudyWindow(profile, showWindow, workspace, route))
                    Application.Run(window);
            }
            catch (Exception error)
            {
                MessageBox.Show(error.Message, Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally { mutex.ReleaseMutex(); }
        }
    }

    private static string ReadArgument(string[] arguments, string option)
    {
        for (int index = 0; index + 1 < arguments.Length; index += 2)
            if (arguments[index] == option) return arguments[index + 1];
        return null;
    }
}

internal sealed class StudyWindow : Form
{
    private const string StartupPage = "https://study-assistant.local/index.html";
    private readonly string install = AppDomain.CurrentDomain.BaseDirectory;
    private readonly string home;
    private readonly string alternateProfile;
    private readonly string workspaceLink;
    private readonly string libraryLink;
    private readonly string logPath;
    private readonly string downloadFolder;
    private readonly EventWaitHandle showWindow;
    private readonly WebView2 view = new WebView2();
    private readonly HttpClient localClient = new HttpClient(new HttpClientHandler
    {
        AllowAutoRedirect = false,
        UseProxy = false,
        UseCookies = false
    }) { Timeout = TimeSpan.FromSeconds(2), MaxResponseContentBufferSize = 64 * 1024 };
    private readonly JavaScriptSerializer json = new JavaScriptSerializer();
    private readonly ToolStripMenuItem openInBrowser = new ToolStripMenuItem("在默认浏览器打开");
    private readonly CancellationTokenSource deepLinks = new CancellationTokenSource();
    private readonly System.Windows.Forms.Timer connectionTimer = new System.Windows.Forms.Timer { Interval = 5000 };
    private readonly StatusStrip connectionStatus = new StatusStrip { Visible = false };
    private readonly ToolStripStatusLabel connectionText = new ToolStripStatusLabel();
    private readonly ToolStripStatusLabel reconnect = new ToolStripStatusLabel("重新连接") { IsLink = true };
    private RegisteredWaitHandle activation;
    private BackendProcess server;
    private Uri endpoint;
    private bool starting;
    private bool leaving;
    private bool exitReady;
    private bool choosingLibrary;
    private bool linkedWeb;
    private string requestedWorkspace;
    private string pendingRoute;
    private string connectedLibrary;
    private string serverSession;
    private string frontendBuild;
    private DateTime? waitingForPage;
    private bool pageFailed;
    private bool checkingConnection;
    private bool retryingConnection;
    private int failedChecks;

    internal StudyWindow(DesktopProfile profile, EventWaitHandle showWindow, string workspace, string route)
    {
        home = profile.PathName;
        alternateProfile = profile.UsesDefault ? null : profile.PathName;
        workspaceLink = Path.Combine(home, "workspace-link");
        libraryLink = Path.Combine(home, "library-link.json");
        requestedWorkspace = workspace;
        pendingRoute = route;
        this.showWindow = showWindow;
        logPath = Path.Combine(home, "desktop.log");
        downloadFolder = Path.Combine(home, "downloads");
        Text = StudyAssistant.Name;
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        ClientSize = new Size(1240, 820);
        MinimumSize = new Size(760, 560);
        StartPosition = FormStartPosition.CenterScreen;
        view.Dock = DockStyle.Fill;
        view.DefaultBackgroundColor = Color.FromArgb(245, 246, 252);
        Controls.Add(view);
        var menu = new MenuStrip();
        var appMenu = new ToolStripMenuItem("学习助手");
        var selectLibrary = new ToolStripMenuItem("选择资料库…");
        selectLibrary.Click += async delegate { await ChooseLibrary(); };
        openInBrowser.Enabled = false;
        openInBrowser.Click += delegate
        {
            if (linkedWeb && view.Source != null && IsApplication(view.Source)) OpenExternal(view.Source);
        };
        appMenu.DropDownItems.AddRange(new ToolStripItem[] { selectLibrary, openInBrowser });
        menu.Items.Add(appMenu);
        MainMenuStrip = menu;
        Controls.Add(menu);
        connectionStatus.Items.Add(connectionText);
        connectionStatus.Items.Add(reconnect);
        Controls.Add(connectionStatus);
        connectionStatus.BringToFront();
        reconnect.Click += async delegate { await RetryConnection(); };
        connectionTimer.Tick += async delegate { await CheckConnection(); };
    }

    protected override async void OnShown(EventArgs e)
    {
        base.OnShown(e);
        try
        {
            activation = ThreadPool.RegisterWaitForSingleObject(showWindow, delegate
            {
                if (!IsHandleCreated || IsDisposed) return;
                try { BeginInvoke((Action)ShowExistingWindow); }
                catch (InvalidOperationException) { }
            }, null, Timeout.Infinite, false);
            ListenForLinks();
            var environment = await CoreWebView2Environment.CreateAsync(null, Path.Combine(home, "WebView"));
            if (IsDisposed) return;
            await view.EnsureCoreWebView2Async(environment);
            var browser = view.CoreWebView2;
            browser.Settings.AreDevToolsEnabled = false;
            browser.Settings.AreBrowserAcceleratorKeysEnabled = false;
            browser.Profile.DefaultDownloadFolderPath = downloadFolder;
            browser.SetVirtualHostNameToFolderMapping("study-assistant.local", Path.Combine(install, "ui"),
                CoreWebView2HostResourceAccessKind.Deny);
            browser.NavigationStarting += NavigationStarting;
            browser.NavigationCompleted += NavigationCompleted;
            browser.ProcessFailed += delegate { ShowPageFailure("桌面显示组件遇到错误。"); };
            browser.AddWebResourceRequestedFilter("http://127.0.0.1:*/*", CoreWebView2WebResourceContext.All);
            browser.WebResourceRequested += (sender, args) =>
            {
                Uri url;
                if (connectedLibrary != null && Uri.TryCreate(args.Request.Uri, UriKind.Absolute, out url) &&
                    IsApplication(url) && url.AbsolutePath.StartsWith("/api/", StringComparison.Ordinal))
                    args.Request.Headers.SetHeader("X-Study-Library", connectedLibrary);
            };
            browser.NewWindowRequested += NewWindowRequested;
            browser.DownloadStarting += DownloadStarting;
            browser.WebMessageReceived += StartupMessage;
            browser.Navigate(StartupPage);
            connectionTimer.Start();
        }
        catch (Exception error)
        {
            if (IsDisposed) return;
            MessageBox.Show(this, "桌面显示组件初始化失败。\n\n资料目录：" + home + "\n" + error.Message,
                StudyAssistant.Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
            Close();
        }
    }

    private void ShowExistingWindow()
    {
        if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
        Activate();
    }

    private async void ListenForLinks()
    {
        try
        {
            await DesktopLink.Listen(route =>
            {
                if (IsHandleCreated && !IsDisposed)
                    BeginInvoke((Action)(() => OpenLink(route)));
            }, deepLinks.Token);
        }
        catch (Exception error)
        {
            if (!IsDisposed) Log("[links] " + error.Message);
        }
    }

    private void OpenLink(string route)
    {
        pendingRoute = route;
        ShowExistingWindow();
        if (endpoint != null && waitingForPage == null && !connectionStatus.Visible) FollowLink();
    }

    private void FollowLink()
    {
        if (pendingRoute == null || endpoint == null) return;
        string route = pendingRoute;
        pendingRoute = null;
        view.CoreWebView2.Navigate(new Uri(endpoint, route).AbsoluteUri);
    }

    private bool IsApplication(Uri url)
    {
        return endpoint != null && url.Scheme == endpoint.Scheme && url.Host == endpoint.Host && url.Port == endpoint.Port;
    }

    private bool IsApplicationResource(Uri url)
    {
        Uri source;
        return IsApplication(url) || (url.Scheme == "blob" &&
            Uri.TryCreate(url.OriginalString.Substring("blob:".Length), UriKind.Absolute, out source) &&
            IsApplication(source));
    }

    private void OpenExternal(Uri url)
    {
        if (url.UserInfo.Length != 0 || (url.Scheme != "https" && url.Scheme != "http" && url.Scheme != "mailto"))
            return;
        try { Process.Start(new ProcessStartInfo(url.AbsoluteUri) { UseShellExecute = true }); }
        catch (System.ComponentModel.Win32Exception error)
        {
            MessageBox.Show(this, "无法打开外部链接。\n\n" + error.Message, StudyAssistant.Name);
        }
    }

    private void NavigationStarting(object sender, CoreWebView2NavigationStartingEventArgs e)
    {
        Uri url;
        if (e.Uri == StartupPage) return;
        if (Uri.TryCreate(e.Uri, UriKind.Absolute, out url) && IsApplicationResource(url))
        {
            if (url.Scheme == "http" && !url.AbsolutePath.StartsWith("/api/", StringComparison.Ordinal))
                waitingForPage = DateTime.UtcNow;
            return;
        }
        e.Cancel = true;
        if (e.IsUserInitiated && Uri.TryCreate(e.Uri, UriKind.Absolute, out url))
            OpenRequestedLink(url);
    }

    private void NavigationCompleted(object sender, CoreWebView2NavigationCompletedEventArgs e)
    {
        if (waitingForPage != null && !e.IsSuccess &&
            e.WebErrorStatus != CoreWebView2WebErrorStatus.OperationCanceled)
            ShowPageFailure("页面加载失败。请重试连接或查看桌面日志。");
    }

    private void OpenRequestedLink(Uri url)
    {
        string route = DesktopLink.Parse(url.OriginalString);
        if (route != null) OpenLink(route);
        else OpenExternal(url);
    }

    private void NewWindowRequested(object sender, CoreWebView2NewWindowRequestedEventArgs e)
    {
        e.Handled = true;
        Uri url;
        if (!Uri.TryCreate(e.Uri, UriKind.Absolute, out url)) return;
        if (IsApplicationResource(url))
            view.CoreWebView2.Navigate(url.AbsoluteUri);
        else if (e.IsUserInitiated)
            OpenRequestedLink(url);
    }

    private void DownloadStarting(object sender, CoreWebView2DownloadStartingEventArgs e)
    {
        e.Handled = true;
        var deferral = e.GetDeferral();
        BeginInvoke((Action)delegate
        {
            using (deferral)
            using (var picker = new SaveFileDialog())
            {
                picker.Title = "保存学习助手文件";
                picker.FileName = Path.GetFileName(e.ResultFilePath);
                picker.DefaultExt = Path.GetExtension(picker.FileName).TrimStart('.');
                picker.InitialDirectory = downloadFolder;
                try
                {
                    if (picker.ShowDialog(this) == DialogResult.OK) e.ResultFilePath = picker.FileName;
                    else e.Cancel = true;
                }
                catch (System.Runtime.InteropServices.COMException error)
                {
                    e.Cancel = true;
                    MessageBox.Show(this, "无法打开保存窗口。\n\n" + error.Message, StudyAssistant.Name);
                }
            }
        });
    }

    private void Reply(string state, string text = null)
    {
        bool hasLibrary = File.Exists(Path.Combine(home, "data", "study.db"));
        view.CoreWebView2.PostWebMessageAsJson(json.Serialize(new { state, text, hasLibrary, alternateProfile }));
    }

    private async Task ChooseLibrary()
    {
        if (starting || leaving || view.CoreWebView2 == null) return;
        if (server != null)
        {
            var choice = MessageBox.Show(this, "切换资料库将停止桌面版后台，正在进行的任务可能中断。继续切换？",
                StudyAssistant.Name, MessageBoxButtons.OKCancel, MessageBoxIcon.Information, MessageBoxDefaultButton.Button2);
            if (choice != DialogResult.OK) return;
            starting = true;
            try { await StopBackend(); }
            finally { starting = false; }
        }
        linkedWeb = false;
        openInBrowser.Enabled = false;
        endpoint = null;
        connectedLibrary = null;
        waitingForPage = null;
        pageFailed = false;
        failedChecks = 0;
        connectionStatus.Visible = false;
        choosingLibrary = true;
        view.CoreWebView2.Navigate(StartupPage);
    }

    private async Task<WebHealth> Probe(int port, string token = null)
    {
        try
        {
            var url = new Uri("http://127.0.0.1:" + port + "/api/ready");
            using (var request = new HttpRequestMessage(HttpMethod.Get, url))
            {
                if (token != null)
                    request.Headers.TryAddWithoutValidation("Cookie", "study_desktop_" + port + "=" + token);
                using (var response = await localClient.SendAsync(request))
                {
                    if (!response.IsSuccessStatusCode) return null;
                    var payload = json.Deserialize<WebHealth>(await response.Content.ReadAsStringAsync());
                    if (payload == null || payload.app != "study-assistant" || payload.status != "ready" ||
                        payload.protocol != 1 || !IsHex(payload.library_id, 32) || !IsHex(payload.frontend_build, 64))
                        return null;
                    return payload;
                }
            }
        }
        catch (HttpRequestException) { return null; }
        catch (TaskCanceledException) { return null; }
        catch (ArgumentException) { return null; }
        catch (InvalidOperationException) { return null; }
    }

    private static bool IsHex(string value, int length)
    {
        return value != null && value.Length == length && value.All(Uri.IsHexDigit);
    }

    private async Task ConnectWeb(string selectedPort, LibraryLink saved = null)
    {
        if (starting || leaving) return;
        starting = true;
        Reply("connecting");
        try
        {
            int port = 0;
            WebHealth ready = null;
            if (saved != null)
            {
                port = saved.port;
                ready = await Probe(port);
                if (ready != null && ready.library_id != saved.library_id) ready = null;
            }
            if (ready == null && (saved != null || string.IsNullOrEmpty(selectedPort)))
            {
                var ports = Enumerable.Range(8000, 11).ToArray();
                var available = await Task.WhenAll(ports.Select(candidate => Probe(candidate)));
                var matches = ports.Select((candidate, index) => new { candidate, ready = available[index] })
                    .Where(item => item.ready != null && (saved == null || item.ready.library_id == saved.library_id)).ToArray();
                if (matches.Length == 0) throw new IOException(saved == null
                    ? "未找到已就绪的 Web 版。请先启动原学习助手，或填写它的端口。"
                    : "未找到已关联的资料库。请启动原学习助手，或明确选择要使用的资料库。");
                if (matches.Length > 1) throw new IOException("找到多个符合条件的学习助手。请确认资料库并填写端口。");
                port = matches[0].candidate;
                ready = matches[0].ready;
            }
            else if (ready == null)
            {
                if (!int.TryParse(selectedPort, NumberStyles.None, CultureInfo.InvariantCulture, out port)
                    || port < 1 || port > 65535 || (ready = await Probe(port)) == null)
                    throw new IOException("这个端口没有就绪的学习助手。请检查原后台的版本和运行状态。");
            }
            if (leaving || IsDisposed) return;
            SaveLink(new LibraryLink { port = port, library_id = ready.library_id });
            OpenWeb(new Uri("http://127.0.0.1:" + port), ready);
        }
        catch (Exception error)
        {
            if (!leaving && !IsDisposed) Reply("connection-error", error.Message);
        }
        finally { starting = false; }
    }

    private void SaveLink(LibraryLink link)
    {
        link.Save(libraryLink, json);
        requestedWorkspace = null;
        File.Delete(workspaceLink);
        File.Delete(Path.Combine(home, "web-port"));
    }

    private void OpenWeb(Uri url, WebHealth ready)
    {
        linkedWeb = true;
        serverSession = null;
        openInBrowser.Enabled = true;
        choosingLibrary = false;
        endpoint = url;
        SetConnection(ready);
        if (pendingRoute == null) view.CoreWebView2.Navigate(endpoint.AbsoluteUri);
        else FollowLink();
    }

    private async Task ConnectWorkspace(string workspace, string expectedLibrary = null)
    {
        if (starting || leaving) return;
        starting = true;
        Reply("workspace-starting");
        try
        {
            string root = Path.GetFullPath(workspace);
            string launcher = Path.Combine(root, "scripts", "runtime", "auto_start.ps1");
            if (!File.Exists(launcher) || !File.Exists(Path.Combine(root, ".venv", "Scripts", "pythonw.exe"))
                || !File.Exists(Path.Combine(root, "frontend", "dist", "index.html")))
                throw new IOException("请选择已能运行 Web 版的学习助手目录，里面应有 start.bat、.venv 和前端构建文件。");

            string result = await Task.Run(() => LaunchWorkspace(root, launcher));
            Uri url;
            if (!Uri.TryCreate(result, UriKind.Absolute, out url) || url.Scheme != "http"
                || url.Host != "127.0.0.1" || url.AbsolutePath != "/" || url.Query.Length != 0
                || url.Fragment.Length != 0 || url.UserInfo.Length != 0)
                throw new IOException("原安装没有返回可用的学习助手地址。请查看桌面日志。");
            var ready = await Probe(url.Port);
            if (ready == null) throw new IOException("原学习助手的前台或资料库尚未就绪。更新后请先重启原后台。");
            if (expectedLibrary != null && expectedLibrary != ready.library_id)
                throw new IOException("原路径中的资料库已变更。请核对后重新选择资料库。");
            if (leaving || IsDisposed) return;
            SaveLink(new LibraryLink { workspace = root, port = url.Port, library_id = ready.library_id });
            OpenWeb(url, ready);
        }
        catch (Exception error)
        {
            if (!leaving && !IsDisposed) Reply("connection-error", error.Message);
        }
        finally { starting = false; }
    }

    private string LaunchWorkspace(string root, string launcher)
    {
        string powershell = Path.Combine(Environment.SystemDirectory, "WindowsPowerShell", "v1.0", "powershell.exe");
        // Match the existing start.bat entry point. This setting applies only to the child process.
        var settings = new ProcessStartInfo(powershell,
            "-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"" + launcher + "\" -NoBrowser -WorkspaceOnly")
        {
            WorkingDirectory = root,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardErrorEncoding = Encoding.UTF8
        };
        using (var process = Process.Start(settings))
        {
            var output = process.StandardOutput.ReadToEndAsync();
            var errors = process.StandardError.ReadToEndAsync();
            if (!process.WaitForExit(110000))
            {
                process.Kill();
                throw new TimeoutException("等待原学习助手启动超时。可查看原目录的 server.err.log。");
            }
            if (process.ExitCode != 0)
            {
                string detail = errors.Result.Trim();
                Log("[workspace] " + detail);
                throw new IOException(detail.Length == 0
                    ? "原学习助手启动失败。可查看桌面日志和原目录的 server.err.log。" : detail);
            }
            return output.Result.Trim();
        }
    }

    private void Log(string message)
    {
        try { File.AppendAllText(logPath, message + Environment.NewLine); }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
    }

    private void SetConnection(WebHealth ready)
    {
        connectedLibrary = ready.library_id;
        frontendBuild = ready.frontend_build;
        failedChecks = 0;
        pageFailed = false;
        connectionStatus.Visible = false;
    }

    private void ShowPageFailure(string detail)
    {
        if (IsDisposed || leaving) return;
        waitingForPage = null;
        pageFailed = true;
        connectionText.Text = detail;
        connectionStatus.Visible = true;
        Log("[frontend] " + detail);
    }

    private async Task CheckConnection()
    {
        if (leaving || starting || retryingConnection || checkingConnection || endpoint == null) return;
        if (waitingForPage != null && DateTime.UtcNow - waitingForPage.Value > TimeSpan.FromSeconds(15))
            ShowPageFailure("页面未完成加载。请重新连接。");
        var current = endpoint;
        var expected = connectedLibrary;
        checkingConnection = true;
        try
        {
            var ready = await Probe(current.Port, serverSession);
            if (IsDisposed || leaving || current != endpoint || expected != connectedLibrary) return;
            if (ready == null || ready.library_id != expected)
            {
                if (++failedChecks < 2 || pageFailed) return;
                connectionText.Text = "已与原资料库断开。";
                connectionStatus.Visible = true;
            }
            else
            {
                failedChecks = 0;
                if (ready.frontend_build != frontendBuild)
                {
                    if (!pageFailed) ShowPageFailure("前台已更新，请重新连接以加载新版本。");
                }
                else if (!pageFailed)
                {
                    connectionStatus.Visible = false;
                    if (waitingForPage == null) FollowLink();
                }
            }
        }
        finally { checkingConnection = false; }
    }

    private async Task RetryConnection()
    {
        if (leaving || starting || retryingConnection || view.CoreWebView2 == null) return;
        retryingConnection = true;
        try
        {
            if (pendingRoute == null && view.Source != null && IsApplication(view.Source) &&
                !view.Source.AbsolutePath.StartsWith("/_desktop/", StringComparison.Ordinal))
                pendingRoute = "/" + view.Source.PathAndQuery.TrimStart('/') + view.Source.Fragment;
            if (server != null && endpoint != null && !server.Process.HasExited)
            {
                var ready = await Probe(endpoint.Port, serverSession);
                if (ready == null || ready.library_id != connectedLibrary)
                    throw new IOException("桌面资料库尚未就绪。请查看日志后重试。");
                SetConnection(ready);
                view.CoreWebView2.Navigate(new Uri(endpoint, "/_desktop/session/" + serverSession).AbsoluteUri);
                return;
            }
            if (server != null) await StopBackend();
            endpoint = null;
            connectedLibrary = null;
            waitingForPage = null;
            connectionStatus.Visible = false;
            choosingLibrary = false;
            view.CoreWebView2.Navigate(StartupPage);
        }
        catch (Exception error) { ShowPageFailure(error.Message); }
        finally { retryingConnection = false; }
    }

    private async Task PrepareLibrary()
    {
        if (choosingLibrary) { Reply("choices"); return; }
        var saved = LibraryLink.Read(libraryLink, json);
        if (requestedWorkspace != null)
        {
            string root = Path.GetFullPath(requestedWorkspace);
            string expected = saved != null && string.Equals(saved.workspace, root, StringComparison.OrdinalIgnoreCase)
                ? saved.library_id : null;
            await ConnectWorkspace(root, expected);
        }
        else if (saved != null && saved.workspace != null) await ConnectWorkspace(saved.workspace, saved.library_id);
        else if (saved != null) await ConnectWeb(null, saved);
        else if (File.Exists(workspaceLink)) await ConnectWorkspace(File.ReadAllText(workspaceLink).Trim());
        else if (File.Exists(Path.Combine(home, "web-port")))
            Reply("connection-error", "旧版只保存了端口。请核对原资料库并选择工作区，或手动确认连接端口。");
        else if (File.Exists(Path.Combine(home, "data", "study.db"))) await StartBackend(null);
        else Reply("choices");
    }

    private async void StartupMessage(object sender, CoreWebView2WebMessageReceivedEventArgs e)
    {
        if (leaving || IsDisposed) return;
        try
        {
            string message = e.TryGetWebMessageAsString();
            if (e.Source != StartupPage)
            {
                Uri source;
                if (!Uri.TryCreate(e.Source, UriKind.Absolute, out source) || !IsApplication(source)) return;
                if (message == "app-ready")
                {
                    waitingForPage = null;
                    pageFailed = false;
                    if (failedChecks < 2)
                    {
                        connectionStatus.Visible = false;
                        FollowLink();
                    }
                }
                else if (message == "app-load-error") ShowPageFailure("前台资源加载失败。请重新连接。");
                return;
            }
            if (message.StartsWith("connect:", StringComparison.Ordinal))
            {
                await ConnectWeb(message.Substring("connect:".Length));
                return;
            }
            switch (message)
            {
                case "prepare":
                    await PrepareLibrary();
                    break;
                case "workspace":
                    if (starting || server != null) return;
                    using (var picker = new FolderBrowserDialog())
                    {
                        picker.Description = "选择现有学习助手安装目录（start.bat 所在的文件夹）";
                        picker.ShowNewFolderButton = false;
                        if (picker.ShowDialog(this) == DialogResult.OK) await ConnectWorkspace(picker.SelectedPath);
                        else Reply("choices");
                    }
                    break;
                case "start":
                    await StartBackend(null);
                    break;
                case "import":
                    if (starting || server != null) return;
                    using (var picker = new OpenFileDialog())
                    {
                        picker.Title = "选择学习助手备份";
                        picker.Filter = "学习助手备份 (*.zip)|*.zip";
                        if (picker.ShowDialog(this) == DialogResult.OK && ConfirmBackupContents(picker.FileName))
                            await StartBackend(picker.FileName);
                        else Reply("choices");
                    }
                    break;
                case "logs":
                    Process.Start(new ProcessStartInfo(File.Exists(logPath) ? logPath : home) { UseShellExecute = true });
                    break;
            }
        }
        catch (Exception error)
        {
            if (!leaving && !IsDisposed) Reply("error", error.Message);
        }
    }

    private bool ConfirmBackupContents(string archive)
    {
        using (var zip = ZipFile.OpenRead(archive))
        {
            if (zip.GetEntry("study.db") == null)
                throw new InvalidDataException("备份中缺少学习助手数据库 study.db。");
            var files = zip.Entries.Where(entry => !String.IsNullOrEmpty(entry.Name)).ToList();
            int originals = files.Count(entry => entry.FullName.StartsWith("uploads/", StringComparison.OrdinalIgnoreCase));
            double size = files.Sum(entry => (double)entry.Length) / 1048576.0;
            var message = String.Format(CultureInfo.CurrentCulture,
                "{0}\n\n文献原件 {1} 个，共 {2} 个文件，解压约 {3:N1} MB。\n数据库中的笔记、报告和模型设置也会随备份导入。\n\n是否导入到新的资料库？",
                Path.GetFileName(archive), originals, files.Count, size);
            return MessageBox.Show(this, message, "预览资料库备份", MessageBoxButtons.OKCancel,
                MessageBoxIcon.Information, MessageBoxDefaultButton.Button2) == DialogResult.OK;
        }
    }

    private async Task StartBackend(string backup)
    {
        if (starting || server != null) return;
        starting = true;
        Reply(backup == null ? "launching" : "restoring");
        Exception failure = null;
        try
        {
            string readyPath = Path.Combine(home, "ready.json");
            File.Delete(readyPath);
            server = new BackendProcess(install, home, logPath, backup);
            var deadline = Stopwatch.StartNew();
            while (deadline.Elapsed < TimeSpan.FromMinutes(backup == null ? 2 : 15) && !leaving)
            {
                if (server.Process.HasExited)
                    throw new IOException("本地服务已退出。请查看日志后重试。");
                if (File.Exists(readyPath))
                {
                    var ready = json.Deserialize<BackendReady>(File.ReadAllText(readyPath));
                    File.Delete(readyPath);
                    if (ready == null || ready.pid != server.Process.Id || ready.port < 1 || ready.port > 65535 ||
                        !IsHex(ready.token, 64))
                        throw new IOException("收到无效的本地服务凭据。");
                    var health = await Probe(ready.port, ready.token);
                    if (leaving || IsDisposed) return;
                    if (health == null) throw new IOException("后台已启动，但前台构建或资料库未就绪。请查看日志。");
                    File.Delete(libraryLink);
                    endpoint = new Uri("http://127.0.0.1:" + ready.port.ToString(CultureInfo.InvariantCulture));
                    serverSession = ready.token;
                    requestedWorkspace = null;
                    File.Delete(Path.Combine(home, "web-port"));
                    File.Delete(workspaceLink);
                    choosingLibrary = false;
                    SetConnection(health);
                    view.CoreWebView2.Navigate(new Uri(endpoint, "/_desktop/session/" + ready.token).AbsoluteUri);
                    return;
                }
                await Task.Delay(100);
            }
            if (!leaving) throw new TimeoutException("等待本地服务超时。请查看日志后重试。");
        }
        catch (Exception error)
        {
            failure = error;
        }
        finally { starting = false; }
        if (failure != null)
        {
            await StopBackend();
            throw new IOException(failure.Message, failure);
        }
    }

    private Task StopBackend()
    {
        var running = server;
        server = null;
        serverSession = null;
        return running == null ? Task.FromResult(0) : Task.Run((Action)running.Stop);
    }

    protected override async void OnFormClosing(FormClosingEventArgs e)
    {
        if (!exitReady && (server != null || leaving))
        {
            e.Cancel = true;
            if (leaving) return;
            var choice = MessageBox.Show(this, "退出可能中断正在进行的任务。再次打开后，可在任务中心查看状态。\n\n退出学习助手？",
                StudyAssistant.Name, MessageBoxButtons.OKCancel, MessageBoxIcon.Information, MessageBoxDefaultButton.Button2);
            if (choice != DialogResult.OK) return;
            leaving = true;
            await StopBackend();
            exitReady = true;
            Close();
            return;
        }
        base.OnFormClosing(e);
        if (!e.Cancel)
        {
            leaving = true;
            if (activation != null) activation.Unregister(null);
            deepLinks.Cancel();
            deepLinks.Dispose();
            connectionTimer.Dispose();
            localClient.Dispose();
        }
    }

    public sealed class BackendReady
    {
        public int pid { get; set; }
        public int port { get; set; }
        public string token { get; set; }
    }

    public sealed class WebHealth
    {
        public string app { get; set; }
        public string status { get; set; }
        public int protocol { get; set; }
        public string library_id { get; set; }
        public string frontend_build { get; set; }
    }
}

internal sealed class BackendProcess
{
    internal readonly Process Process;
    private readonly StreamWriter log;

    internal BackendProcess(string install, string home, string logPath, string backup)
    {
        log = new StreamWriter(logPath, true, new UTF8Encoding(false)) { AutoFlush = true };
        var arguments = "-B " + Quote(Path.Combine(install, "app", "desktop_runner.py")) + " " + Quote(home);
        if (backup != null) arguments += " " + Quote(backup);
        var info = new ProcessStartInfo(Path.Combine(install, "runtime", "python.exe"), arguments)
        {
            WorkingDirectory = home,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8
        };
        info.EnvironmentVariables.Remove("PYTHONHOME");
        info.EnvironmentVariables.Remove("PYTHONPATH");
        Process = new Process { StartInfo = info };
        Process.OutputDataReceived += LogLine;
        Process.ErrorDataReceived += LogLine;
        try
        {
            Process.Start();
            Process.BeginOutputReadLine();
            Process.BeginErrorReadLine();
        }
        catch
        {
            Process.Dispose();
            log.Dispose();
            throw;
        }
    }

    private static string Quote(string path)
    {
        // Windows filenames cannot contain quotes. Escape a trailing path separator for argv parsing.
        return "\"" + path + new string('\\', path.Length - path.TrimEnd('\\').Length) + "\"";
    }

    private void LogLine(object sender, DataReceivedEventArgs e)
    {
        if (e.Data != null)
            lock (log) log.WriteLine(e.Data);
    }

    internal void Stop()
    {
        try
        {
            try { Process.StandardInput.Close(); }
            catch (IOException) { }
            if (!Process.WaitForExit(12000)) Process.Kill();
            Process.WaitForExit();
        }
        catch (InvalidOperationException) { }
        finally
        {
            Process.Dispose();
            lock (log) log.Dispose();
        }
    }
}
