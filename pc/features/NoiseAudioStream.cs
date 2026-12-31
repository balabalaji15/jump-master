using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

// A WinMM microphone stream (16-bit mono) whose audio is filtered by
// NoiseCancellation before Windows speech recognition reads it. Used by
// Native.cs when Smart Noise Cancellation is on. Never written to disk.
sealed class FilteredWaveInStream : Stream {
    const int Buffers = 8;
    const int WaveMapper = -1, CallbackEvent = 0x50000, Done = 1;
    [StructLayout(LayoutKind.Sequential, Pack = 2)]
    struct WaveFormat {
        public short Tag, Channels; public int SamplesPerSec, AvgBytesPerSec; public short BlockAlign, BitsPerSample, Size;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct WaveHeader {
        public IntPtr Data; public int BufferLength, BytesRecorded; public IntPtr User; public int Flags, Loops; public IntPtr Next, Reserved;
    }
    [DllImport("winmm.dll")] static extern int waveInOpen(out IntPtr h, int device, ref WaveFormat format, IntPtr callback, IntPtr instance, int flags);
    [DllImport("winmm.dll")] static extern int waveInPrepareHeader(IntPtr h, IntPtr header, int size);
    [DllImport("winmm.dll")] static extern int waveInUnprepareHeader(IntPtr h, IntPtr header, int size);
    [DllImport("winmm.dll")] static extern int waveInAddBuffer(IntPtr h, IntPtr header, int size);
    [DllImport("winmm.dll")] static extern int waveInStart(IntPtr h);
    [DllImport("winmm.dll")] static extern int waveInReset(IntPtr h);
    [DllImport("winmm.dll")] static extern int waveInClose(IntPtr h);
    static readonly int HeaderSize = Marshal.SizeOf(typeof(WaveHeader));

    readonly NoiseCancellation filter;
    readonly object gate = new object();
    readonly System.Collections.Generic.Queue<byte[]> ready = new System.Collections.Generic.Queue<byte[]>();
    byte[] current = new byte[0];
    int currentAt;
    IntPtr device;
    readonly IntPtr[] headers = new IntPtr[Buffers];
    AutoResetEvent signal;
    Thread thread;
    volatile bool open;
    bool disposed;

    public FilteredWaveInStream(int rate, bool noiseCancellation){
        filter = new NoiseCancellation(noiseCancellation);
        signal = new AutoResetEvent(false);
        var format = new WaveFormat{Tag=1,Channels=1,SamplesPerSec=rate,AvgBytesPerSec=rate*2,BlockAlign=2,BitsPerSample=16,Size=0};
        try{
            int err = waveInOpen(out device, WaveMapper, ref format, signal.SafeWaitHandle.DangerousGetHandle(), IntPtr.Zero, CallbackEvent);
            if(err != 0) throw new IOException("Microphone could not open (code " + err + ").");
            int bytes = Math.Max(320, rate * 2 / 25);
            for(int i = 0; i < Buffers; i++){
                headers[i] = Marshal.AllocHGlobal(HeaderSize);
                var h = new WaveHeader{Data = Marshal.AllocHGlobal(bytes), BufferLength = bytes};
                Marshal.StructureToPtr(h, headers[i], false);
                if(waveInPrepareHeader(device, headers[i], HeaderSize) != 0 || waveInAddBuffer(device, headers[i], HeaderSize) != 0)
                    throw new IOException("Microphone could not prepare.");
            }
            open = true;
            if(waveInStart(device) != 0) throw new IOException("Microphone could not start.");
            thread = new Thread(Pump){IsBackground=true,Name="Filtered microphone"};
            thread.Start();
        }catch{
            Release();
            throw;
        }
    }
    void Pump(){
        int next = 0;
        try{
            while(open){
                signal.WaitOne(80);
                while(open){
                    var h = (WaveHeader)Marshal.PtrToStructure(headers[next], typeof(WaveHeader));
                    if((h.Flags & Done) == 0) break;
                    if(h.BytesRecorded > 0){
                        var pcm = new byte[h.BytesRecorded];
                        Marshal.Copy(h.Data, pcm, 0, pcm.Length);
                        byte[] clean = filter.Process(pcm);
                        if(clean != null && clean.Length > 0){
                            lock(gate){ready.Enqueue(clean);Monitor.PulseAll(gate);}
                        }
                    }
                    h.Flags &= ~Done; h.BytesRecorded = 0;
                    Marshal.StructureToPtr(h, headers[next], false);
                    if(open) waveInAddBuffer(device, headers[next], HeaderSize);
                    next = (next + 1) % Buffers;
                }
            }
        }catch(Exception){
            lock(gate){open = false; Monitor.PulseAll(gate);}
        }
    }
    public override bool CanRead { get { return !disposed; } }
    public override bool CanSeek { get { return false; } }
    public override bool CanWrite { get { return false; } }
    public override long Length { get { throw new NotSupportedException(); } }
    public override long Position { get { throw new NotSupportedException(); } set { throw new NotSupportedException(); } }
    public override void Flush(){}
    public override long Seek(long offset, SeekOrigin origin){ throw new NotSupportedException(); }
    public override void SetLength(long value){ throw new NotSupportedException(); }
    public override void Write(byte[] buffer, int offset, int count){ throw new NotSupportedException(); }
    public override int Read(byte[] buffer, int offset, int count){
        if(buffer == null) throw new ArgumentNullException("buffer");
        if(count <= 0) return 0;
        lock(gate){
            while(true){
                if(currentAt < current.Length){
                    int take = Math.Min(count, current.Length - currentAt);
                    Buffer.BlockCopy(current, currentAt, buffer, offset, take);
                    currentAt += take;
                    return take;
                }
                if(ready.Count > 0){
                    current = ready.Dequeue(); currentAt = 0;
                    continue;
                }
                if(!open) return 0;
                Monitor.Wait(gate, 100);
            }
        }
    }
    protected override void Dispose(bool disposing){
        if(disposed) return;
        disposed = true;
        try{Release();}finally{base.Dispose(disposing);}
    }
    void Release(){
        open = false;
        if(signal != null) signal.Set();
        var t = thread; thread = null;
        if(device != IntPtr.Zero && t != null && t != Thread.CurrentThread) t.Join(500);
        if(device != IntPtr.Zero){
            waveInReset(device);
            for(int i = 0; i < Buffers; i++) if(headers[i] != IntPtr.Zero) waveInUnprepareHeader(device, headers[i], HeaderSize);
            waveInClose(device); device = IntPtr.Zero;
        }
        for(int i = 0; i < Buffers; i++){
            if(headers[i] == IntPtr.Zero) continue;
            var h = (WaveHeader)Marshal.PtrToStructure(headers[i], typeof(WaveHeader));
            if(h.Data != IntPtr.Zero) Marshal.FreeHGlobal(h.Data);
            Marshal.FreeHGlobal(headers[i]); headers[i] = IntPtr.Zero;
        }
        if(signal != null){signal.Dispose(); signal = null;}
    }
}
