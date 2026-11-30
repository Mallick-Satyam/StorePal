export async function wavRecording(blob) {
    const audio = new AudioContext();
    try {
        const decoded = await audio.decodeAudioData(await blob.arrayBuffer());
        const offline = new OfflineAudioContext(1, Math.ceil(decoded.duration * 16000), 16000);
        const source = offline.createBufferSource();
        source.buffer = decoded;
        source.connect(offline.destination);
        source.start();
        const samples = (await offline.startRendering()).getChannelData(0);
        const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
        const label = (offset, text) => {
            for (let i = 0; i < text.length; i++)
                view.setUint8(offset + i, text.charCodeAt(i));
        };
        label(0, "RIFF");
        view.setUint32(4, view.byteLength - 8, true);
        label(8, "WAVEfmt ");
        view.setUint32(16, 16, true);
        view.setUint16(20, 1, true);
        view.setUint16(22, 1, true);
        view.setUint32(24, 16000, true);
        view.setUint32(28, 32000, true);
        view.setUint16(32, 2, true);
        view.setUint16(34, 16, true);
        label(36, "data");
        view.setUint32(40, samples.length * 2, true);
        samples.forEach((sample, i) => view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, sample)) * 32767, true));
        return new Blob([view.buffer], { type: "audio/wav" });
    }
    finally {
        await audio.close();
    }
}
export function stopAfterSilence(stream, stop) {
    const context = new AudioContext();
    const source = context.createMediaStreamSource(stream);
    const analyser = context.createAnalyser();
    analyser.fftSize = 1024;
    source.connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    let lastSpeech = performance.now();
    let heardSpeech = false;
    const monitor = window.setInterval(() => {
        if (context.state !== "running")
            return;
        analyser.getFloatTimeDomainData(samples);
        const rms = Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length);
        const now = performance.now();
        if (rms >= 0.015) {
            heardSpeech = true;
            lastSpeech = now;
        }
        else if (now - lastSpeech >= (heardSpeech ? 2000 : 3000)) {
            stop();
        }
    }, 60);
    void context.resume().catch(() => { });
    return () => {
        clearInterval(monitor);
        source.disconnect();
        void context.close().catch(() => { });
    };
}
