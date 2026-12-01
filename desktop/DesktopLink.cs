using System;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

internal sealed class LibraryLink
{
    public string workspace { get; set; }
    public string library_id { get; set; }
    public int port { get; set; }

    internal static LibraryLink Read(string path, JavaScriptSerializer json)
    {
        if (!File.Exists(path)) return null;
        var link = json.Deserialize<LibraryLink>(File.ReadAllText(path));
        if (link == null || link.port < 1 || link.port > 65535 ||
            !Regex.IsMatch(link.library_id ?? "", @"\A[a-f0-9]{32}\z"))
            throw new IOException("保存的资料库关联无效。请重新选择资料库。");
        return link;
    }

    internal void Save(string path, JavaScriptSerializer json)
    {
        string temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            File.WriteAllText(temporary, json.Serialize(this));
            if (File.Exists(path)) File.Replace(temporary, path, null);
            else File.Move(temporary, path);
        }
        finally { File.Delete(temporary); }
    }
}

internal static class DesktopLink
{
    private static readonly string PipeName = "StudyAssistant.Desktop.Links." + Process.GetCurrentProcess().SessionId;
    private const int Limit = 160;
    private static readonly Regex Route = new Regex(
        @"\A(?i:study-assistant://open)(?<path>/reader/[1-9][0-9]{0,17}|/[a-z-]+(?:/[a-z-]+)?|/)?(?<page>\?page=[1-9][0-9]{0,5})?\z",
        RegexOptions.CultureInvariant);

    internal static string Parse(string url)
    {
        if (url == null || url.Length > Limit) return null;
        Match match = Route.Match(url);
        if (!match.Success) return null;
        string path = match.Groups["path"].Value;
        string page = match.Groups["page"].Value;
        if (page.Length != 0 && !path.StartsWith("/reader/", StringComparison.Ordinal)) return null;
        return (path.Length == 0 ? "/" : path) + page;
    }

    internal static bool Send(string url)
    {
        try
        {
            using (var pipe = new NamedPipeClientStream(".", PipeName, PipeDirection.Out))
            {
                pipe.Connect(3000);
                byte[] message = Encoding.ASCII.GetBytes(url + "\n");
                pipe.Write(message, 0, message.Length);
            }
            return true;
        }
        catch (IOException) { return false; }
        catch (TimeoutException) { return false; }
        catch (UnauthorizedAccessException) { return false; }
    }

    internal static async Task Listen(Action<string> receive, CancellationToken cancellation)
    {
        var security = new PipeSecurity();
        using (var identity = WindowsIdentity.GetCurrent())
        {
            // Restrict the pipe to this logon session, including Fast User Switching.
            SecurityIdentifier logon = null;
            foreach (IdentityReference group in identity.Groups)
                if (group.Value.StartsWith("S-1-5-5-", StringComparison.Ordinal))
                    logon = (SecurityIdentifier)group;
            security.AddAccessRule(new PipeAccessRule(logon ?? identity.User, PipeAccessRights.FullControl, AccessControlType.Allow));
        }
        while (!cancellation.IsCancellationRequested)
        {
            using (var pipe = new NamedPipeServerStream(PipeName, PipeDirection.In, NamedPipeServerStream.MaxAllowedServerInstances,
                PipeTransmissionMode.Byte, PipeOptions.Asynchronous, 512, 512, security))
            using (cancellation.Register(pipe.Dispose))
            {
                try
                {
                    await pipe.WaitForConnectionAsync().ConfigureAwait(false);
                    using (var timeout = new CancellationTokenSource(2000))
                    using (timeout.Token.Register(pipe.Dispose))
                    {
                        var bytes = new byte[Limit + 1];
                        for (int length = 0; length < bytes.Length;)
                        {
                            int count = await pipe.ReadAsync(bytes, length, bytes.Length - length).ConfigureAwait(false);
                            if (count == 0) break;
                            length += count;
                            if (bytes[length - 1] != '\n') continue;
                            string route = Parse(Encoding.ASCII.GetString(bytes, 0, length - 1));
                            if (route != null && !cancellation.IsCancellationRequested) receive(route);
                            break;
                        }
                    }
                }
                catch (IOException) { }
                catch (ObjectDisposedException) { }
            }
        }
    }
}
