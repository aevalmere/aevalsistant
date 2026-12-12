using System;
using System.Collections.Generic;
using System.IO;
using System.Media;
using System.Reflection;
using System.Runtime.InteropServices;

namespace Aevalsistant
{
    // The optional chime when a card appears. Every sound is synthesized by tools/make-sounds.py
    // and embedded in the exe, so there is nothing to license and no file to go missing.
    static class Sound
    {
        // The choices in Settings, in the order settings.ini numbers them.
        public static readonly string[] Styles = { "Glass", "Marimba", "Bell", "Harp", "Blip" };
        public static readonly string[] Volumes = { "Quiet", "Soft", "Normal", "Loud", "Max" };

        static readonly string[] Prefixes = { "", "marimba-", "bell-", "harp-", "blip-" };
        // The files peak at -12 dBFS, so the loudest step still stays a decibel under full scale.
        static readonly double[] GainDb = { -12, -6, 0, 6, 11 };

        // One player per sound and volume, made on first use and kept for the life of the app.
        // SoundPlayer copies the WAV out of its stream and hands that copy to
        // PlaySound(SND_MEMORY | SND_ASYNC), so the copy must outlive the sound; the player holds it.
        static readonly Dictionary<string, SoundPlayer> players = new Dictionary<string, SoundPlayer>();

        const int QUNS_BUSY = 2, QUNS_RUNNING_D3D_FULL_SCREEN = 3, QUNS_PRESENTATION_MODE = 4;
        [DllImport("shell32.dll")] static extern int SHQueryUserNotificationState(out int state);

        public static void Play(ToastKind kind, Settings settings) => Play(kind, settings.SoundStyle, settings.Volume);

        public static void Play(ToastKind kind, int style, int volume)
        {
            if (kind == ToastKind.Info || DoNotDisturb()) return;
            try
            {
                string name = ResourceName(kind, style);
                volume = Math.Max(0, Math.Min(GainDb.Length - 1, volume));
                string key = name + "|" + volume;
                if (!players.TryGetValue(key, out var player)) players[key] = player = Load(name, GainDb[volume]);
                // Returns at once and plays on a system thread. Windows plays one such sound per
                // process, so a newer chime cuts off one still ringing, which is what we want.
                player?.Play();
            }
            // SoundPlayer checks the header before playing and refuses anything but PCM WAV.
            catch (InvalidOperationException) { }
            // Load waits for a load already in progress and gives up after LoadTimeout.
            catch (TimeoutException) { }
        }

        public static string ResourceName(ToastKind kind, int style) =>
            Prefixes[style >= 0 && style < Prefixes.Length ? style : 0] + (kind == ToastKind.Done ? "done.wav" : "needs-you.wav");

        static SoundPlayer Load(string name, double gainDb)
        {
            // The resource stream is a view of the exe image already in memory, so there is no
            // handle to close.
            var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
            if (s == null) return null;
            var wav = new byte[s.Length];
            for (int got = 0, n; got < wav.Length && (n = s.Read(wav, got, wav.Length - got)) > 0; got += n) { }
            var player = new SoundPlayer(new MemoryStream(Scaled(wav, gainDb)));
            player.Load();
            return player;
        }

        // A copy of a 16-bit PCM WAV with every sample multiplied by the gain. PlaySound has no
        // volume of its own, and changing the process's volume in the Windows mixer would outlive
        // the app, so the samples carry it. Anything that would pass full scale is held there.
        internal static byte[] Scaled(byte[] wav, double gainDb)
        {
            var copy = (byte[])wav.Clone();
            if (gainDb == 0) return copy;
            double gain = Math.Pow(10, gainDb / 20);
            for (int at = 12; at + 8 <= copy.Length;)
            {
                int size = BitConverter.ToInt32(copy, at + 4), body = at + 8;
                if (size < 0 || body + size > copy.Length) break;
                if (copy[at] == 'd' && copy[at + 1] == 'a' && copy[at + 2] == 't' && copy[at + 3] == 'a')
                {
                    for (int i = body; i + 1 < body + size; i += 2)
                    {
                        int v = (int)Math.Round((short)(copy[i] | copy[i + 1] << 8) * gain);
                        v = Math.Max(short.MinValue, Math.Min(short.MaxValue, v));
                        copy[i] = (byte)v;
                        copy[i + 1] = (byte)(v >> 8);
                    }
                    break;
                }
                at = body + size + (size & 1);   // chunks are padded to an even length
            }
            return copy;
        }

        // Windows holds its own notification sounds back during a full-screen app, a game, or a
        // presentation; so do we.
        static bool DoNotDisturb() =>
            SHQueryUserNotificationState(out int state) == 0
            && (state == QUNS_BUSY || state == QUNS_RUNNING_D3D_FULL_SCREEN || state == QUNS_PRESENTATION_MODE);
    }
}
