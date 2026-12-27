// Saves the first frame of each video as a JPEG, using macOS's built-in AVFoundation.
// usage: swift video_first_frame.swift <maxSize|0> <quality 0-1> <in> <out> [<in> <out> ...]
import AVFoundation
import Foundation
import ImageIO
import UniformTypeIdentifiers

let args = CommandLine.arguments
guard args.count >= 5, (args.count - 3) % 2 == 0,
      let maxSize = Double(args[1]), let quality = Double(args[2]) else {
    FileHandle.standardError.write("usage: video_first_frame <maxSize|0> <quality> <in> <out> ...\n".data(using: .utf8)!)
    exit(2)
}

var failures = 0
var i = 3
while i + 1 < args.count {
    let input = URL(fileURLWithPath: args[i]), output = URL(fileURLWithPath: args[i + 1])
    i += 2
    do {
        let gen = AVAssetImageGenerator(asset: AVURLAsset(url: input))
        gen.appliesPreferredTrackTransform = true            // phone videos: keep them upright
        gen.requestedTimeToleranceBefore = .zero
        gen.requestedTimeToleranceAfter = .zero
        if maxSize > 0 { gen.maximumSize = CGSize(width: maxSize, height: maxSize) }
        let image = try gen.copyCGImage(at: .zero, actualTime: nil)
        guard let dest = CGImageDestinationCreateWithURL(output as CFURL, UTType.jpeg.identifier as CFString, 1, nil) else {
            throw NSError(domain: "frame", code: 1, userInfo: [NSLocalizedDescriptionKey: "cannot write output"])
        }
        CGImageDestinationAddImage(dest, image, [kCGImageDestinationLossyCompressionQuality: quality] as CFDictionary)
        if !CGImageDestinationFinalize(dest) {
            throw NSError(domain: "frame", code: 2, userInfo: [NSLocalizedDescriptionKey: "cannot save JPEG"])
        }
        print("OK \(input.lastPathComponent)")
    } catch {
        failures += 1
        print("FAIL \(input.lastPathComponent): \(error.localizedDescription)")
    }
}
exit(failures == 0 ? 0 : 1)
