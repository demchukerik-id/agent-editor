// Native messaging host for the Agent Editor Link extension (C# 5, .NET Framework, no dependencies).
// Chrome protocol: 4-byte little-endian length + UTF-8 JSON, on stdin and stdout.
// Accepted messages: {"type":"page","url":"http(s)://...","title":"<= 500 chars"}.
// Each accepted one is appended as one JSON line to the outbox file.
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Web.Script.Serialization;

static class LinkHost
{
	const int MaxMessage = 1024 * 1024; // Chrome's own limit for messages to a host
	const int MaxTitle = 500;
	const int MaxUrl = 8192;

	static string OutboxPath()
	{
		string p = Environment.GetEnvironmentVariable("AGENT_EDITOR_LINK_OUTBOX");
		if (!string.IsNullOrEmpty(p)) return p;
		string root = Environment.GetEnvironmentVariable("LOCALAPPDATA");
		return Path.Combine(Path.Combine(Path.Combine(root, "AgentBrowser"), "link"), "outbox.jsonl");
	}

	static int Main()
	{
		Stream stdin = Console.OpenStandardInput();
		Stream stdout = Console.OpenStandardOutput();
		while (true)
		{
			byte[] head = ReadExact(stdin, 4);
			if (head == null) return 0; // browser closed the pipe
			int len = BitConverter.ToInt32(head, 0);
			if (len < 0 || len > MaxMessage) return 1; // cannot resync after a bad length
			byte[] body = ReadExact(stdin, len);
			if (body == null) return 1;
			string error = Handle(Encoding.UTF8.GetString(body));
			Reply(stdout, error);
		}
	}

	static string Handle(string json)
	{
		Dictionary<string, object> m;
		try
		{
			m = new JavaScriptSerializer().DeserializeObject(json) as Dictionary<string, object>;
		}
		catch (Exception) { return "malformed json"; }
		if (m == null) return "message must be an object";
		if (!(Get(m, "type") is string) || (string)Get(m, "type") != "page") return "unknown type";
		string url = Get(m, "url") as string;
		string title = Get(m, "title") as string;
		if (url == null || url.Length > MaxUrl) return "bad url";
		Uri u;
		if (!Uri.TryCreate(url, UriKind.Absolute, out u)) return "bad url";
		if (u.Scheme != Uri.UriSchemeHttp && u.Scheme != Uri.UriSchemeHttps) return "only http and https urls";
		if (title == null) title = "";
		if (title.Length > MaxTitle) title = title.Substring(0, MaxTitle);
		Dictionary<string, object> line = new Dictionary<string, object>();
		line["type"] = "page";
		line["url"] = url;
		line["title"] = title;
		line["receivedAt"] = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ");
		try
		{
			string path = OutboxPath();
			Directory.CreateDirectory(Path.GetDirectoryName(path));
			File.AppendAllText(path, new JavaScriptSerializer().Serialize(line) + "\n", new UTF8Encoding(false));
		}
		catch (Exception) { return "cannot write outbox"; }
		return null;
	}

	static object Get(Dictionary<string, object> m, string key)
	{
		object v;
		return m.TryGetValue(key, out v) ? v : null;
	}

	static void Reply(Stream stdout, string error)
	{
		Dictionary<string, object> r = new Dictionary<string, object>();
		r["ok"] = error == null;
		if (error != null) r["error"] = error;
		byte[] body = Encoding.UTF8.GetBytes(new JavaScriptSerializer().Serialize(r));
		stdout.Write(BitConverter.GetBytes(body.Length), 0, 4);
		stdout.Write(body, 0, body.Length);
		stdout.Flush();
	}

	static byte[] ReadExact(Stream s, int n)
	{
		byte[] buf = new byte[n];
		int got = 0;
		while (got < n)
		{
			int r = s.Read(buf, got, n - got);
			if (r <= 0) return null;
			got += r;
		}
		return buf;
	}
}
