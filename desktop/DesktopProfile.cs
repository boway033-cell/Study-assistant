using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;

internal sealed class DesktopProfile
{
    private const string Marker = ".study-assistant-profile";
    internal readonly string PathName;
    internal readonly bool UsesDefault;

    private DesktopProfile(string path, bool usesDefault)
    {
        PathName = path;
        UsesDefault = usesDefault;
    }

    internal static DesktopProfile Select(string program, string overridePath)
    {
        if (!string.IsNullOrWhiteSpace(overridePath))
            return Select(new[] { overridePath }, PromptForFolder);

        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string user = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        bool portable = File.Exists(Path.Combine(program, "StudyAssistant.portable"));
        var parent = new DirectoryInfo(program).Parent;
        string key = portable ? "portable-" + PortableKey(program) : "installed";
        string primary = portable ? Path.Combine(program, "profile") : Under(local, "StudyAssistant");
        return Select(new[]
        {
            primary,
            portable || parent == null ? null : Path.Combine(parent.FullName, "profile"),
            Under(local, "StudyAssistant", "profiles", key),
            Under(user, "StudyAssistantData", key)
        }, PromptForFolder);
    }

    internal static DesktopProfile Select(string[] paths, Func<string, string> choose)
    {
        var candidates = paths.Where(path => !string.IsNullOrWhiteSpace(path))
            .Select(Path.GetFullPath).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        string preferred = candidates.FirstOrDefault();

        // Preserve a previously selected library even if an earlier location becomes writable later.
        string existing = candidates.FirstOrDefault(path => ContainsProfile(path, false))
            ?? candidates.FirstOrDefault(path => ContainsProfile(path, true));
        string failed = existing ?? preferred;
        if (existing != null)
        {
            if (TryPrepare(existing)) return new DesktopProfile(existing, existing == preferred);
        }
        else
        {
            foreach (string candidate in candidates)
                if (TryPrepare(candidate)) return new DesktopProfile(candidate, candidate == preferred);
        }

        while (true)
        {
            string selected = choose(failed);
            if (string.IsNullOrWhiteSpace(selected)) return null;
            selected = Path.GetFullPath(selected);
            if (TryPrepare(selected)) return new DesktopProfile(selected, selected == preferred);
            failed = selected;
        }
    }

    private static string Under(string root, params string[] suffix)
    {
        return string.IsNullOrWhiteSpace(root) ? null : Path.Combine(new[] { root }.Concat(suffix).ToArray());
    }

    private static string PortableKey(string program)
    {
        string normalized = Path.GetFullPath(program).TrimEnd('\\', '/').ToUpperInvariant();
        using (var hash = SHA256.Create())
            return BitConverter.ToString(hash.ComputeHash(Encoding.UTF8.GetBytes(normalized)), 0, 8)
                .Replace("-", "").ToLowerInvariant();
    }

    private static bool ContainsProfile(string path, bool includeMarker)
    {
        if (!Directory.Exists(path)) return false;
        try
        {
            return Directory.EnumerateFileSystemEntries(path).Select(Path.GetFileName).Any(
                name => name.Equals("data", StringComparison.OrdinalIgnoreCase) ||
                    name.Equals("web-port", StringComparison.OrdinalIgnoreCase) ||
                    name.Equals("library-link.json", StringComparison.OrdinalIgnoreCase) ||
                    name.Equals("workspace-link", StringComparison.OrdinalIgnoreCase) ||
                    (includeMarker && name.Equals(Marker, StringComparison.OrdinalIgnoreCase)));
        }
        catch (UnauthorizedAccessException) { return true; }
        catch (IOException) { return true; }
    }

    private static bool TryPrepare(string path)
    {
        try
        {
            CheckWrites(path);
            string data = Path.Combine(path, "data");
            if (Directory.Exists(data) || File.Exists(data)) CheckWrites(data);
            CheckWrites(Path.Combine(path, "WebView"));
            CheckWrites(Path.Combine(path, "downloads"));
            string marker = Path.Combine(path, Marker);
            if (!File.Exists(marker))
                File.WriteAllText(marker, "Study Assistant desktop profile\n");
            return true;
        }
        catch (UnauthorizedAccessException) { return false; }
        catch (IOException) { return false; }
    }

    private static void CheckWrites(string path)
    {
        Directory.CreateDirectory(path);
        using (var file = new FileStream(Path.Combine(path, Guid.NewGuid().ToString("N") + ".tmp"),
            FileMode.CreateNew, FileAccess.Write, FileShare.None, 128, FileOptions.DeleteOnClose))
        {
            file.WriteByte(1);
        }
    }

    private static string PromptForFolder(string failed)
    {
        using (var picker = new FolderBrowserDialog())
        {
            picker.Description = "学习助手无法写入原资料目录。请选择一个你有写入权限的资料文件夹。"
                + (string.IsNullOrEmpty(failed) ? "" : "\n当前目录：" + failed);
            picker.ShowNewFolderButton = true;
            return picker.ShowDialog() == DialogResult.OK ? picker.SelectedPath : null;
        }
    }
}
