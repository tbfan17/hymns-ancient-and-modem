// Speak each line in one of the Mac's voices; save the sound and where each word begins.
// usage: speak <voice id> <outdir> <prefix> < lines.txt
import AVFoundation

let args = CommandLine.arguments
let synth = AVSpeechSynthesizer()
let voice = AVSpeechSynthesisVoice(identifier: args[1])!
var n = 0
while let line = readLine() {
    let u = AVSpeechUtterance(string: line)
    u.voice = voice
    u.rate = 0.42
    var samples: [Float] = [], starts: [Int] = [], rate = 0.0, heard = Date()
    synth.write(u, toBufferCallback: { b in
        guard let p = b as? AVAudioPCMBuffer else { return }
        heard = Date()
        rate = p.format.sampleRate
        if let f = p.floatChannelData {
            samples += UnsafeBufferPointer(start: f[0], count: Int(p.frameLength))
        } else if let i = p.int16ChannelData {
            samples += UnsafeBufferPointer(start: i[0], count: Int(p.frameLength)).map { Float($0) / 32768 }
        }
    }, toMarkerCallback: { marks in
        for m in marks where m.mark == .word { starts.append(Int(m.byteSampleOffset) / 4) }
    })
    // No reliable "finished" signal arrives, so wait until the sound has stopped coming.
    while Date().timeIntervalSince(heard) < (samples.isEmpty ? 10 : 0.4) { RunLoop.main.run(until: Date().addingTimeInterval(0.02)) }
    let base = "\(args[2])/\(args[3])\(String(format: "%02d", n))"
    try! samples.withUnsafeBytes { Data($0) }.write(to: URL(fileURLWithPath: base + ".f32"))
    try! "\(Int(rate)) \(starts.map(String.init).joined(separator: " "))".write(toFile: base + ".txt", atomically: true, encoding: .utf8)
    n += 1
}
