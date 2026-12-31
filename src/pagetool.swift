// Reads one PDF or image on stdin. Writes JSON on stdout: page JPEGs (base64) and their text.
// Writes no files. The caller runs it in a sandbox with no network and no file writes.
// Exit codes: 10 cannot decode, 11 password protected, 12 too many pages, 13 too many pixels.
import Foundation
import CoreGraphics
import ImageIO
import Vision

let args = CommandLine.arguments
guard args.count == 5, let maxPages = Int(args[2]), let maxSide = Int(args[3]), let maxPixels = Int(args[4]) else { exit(64) }
let isPDF = args[1] == "pdf"
let data = FileHandle.standardInput.readDataToEndOfFile()

func canvas(_ w: Int, _ h: Int) -> CGContext? {
    let c = CGContext(data: nil, width: max(w, 1), height: max(h, 1), bitsPerComponent: 8, bytesPerRow: 0,
                      space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)
    c?.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
    c?.fill(CGRect(x: 0, y: 0, width: w, height: h))
    return c
}

var pages: [CGImage] = []
if isPDF {
    guard let p = CGDataProvider(data: data as CFData), let doc = CGPDFDocument(p) else { exit(10) }
    if doc.isEncrypted && !doc.isUnlocked { exit(11) }
    if doc.numberOfPages < 1 { exit(10) }
    if doc.numberOfPages > maxPages { exit(12) }
    for n in 1...doc.numberOfPages {
        guard let page = doc.page(at: n) else { exit(10) }
        var box = page.getBoxRect(.cropBox).standardized
        if page.rotationAngle % 180 != 0 { box.size = CGSize(width: box.height, height: box.width) }
        guard box.width >= 1, box.height >= 1, box.width.isFinite, box.height.isFinite else { exit(10) }
        let s = CGFloat(maxSide) / max(box.width, box.height)
        let w = Int(box.width * s), h = Int(box.height * s)
        guard let c = canvas(w, h) else { exit(10) }
        c.scaleBy(x: s, y: s)
        c.concatenate(page.getDrawingTransform(.cropBox, rect: CGRect(origin: .zero, size: box.size), rotate: 0, preserveAspectRatio: true))
        c.drawPDFPage(page)
        guard let img = c.makeImage() else { exit(10) }
        pages.append(img)
    }
} else {
    guard let src = CGImageSourceCreateWithData(data as CFData, nil), CGImageSourceGetCount(src) > 0,
          let props = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [CFString: Any],
          let w = props[kCGImagePropertyPixelWidth] as? Int, let h = props[kCGImagePropertyPixelHeight] as? Int,
          w > 0, h > 0 else { exit(10) }
    if w > maxPixels / h { exit(13) }
    let opts: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true,
                                 kCGImageSourceCreateThumbnailWithTransform: true,
                                 kCGImageSourceThumbnailMaxPixelSize: maxSide]
    // Decoding the whole image first makes a cut-off file fail instead of giving half a page.
    guard let full = CGImageSourceCreateImageAtIndex(src, 0, [kCGImageSourceShouldCacheImmediately: true] as CFDictionary),
          full.dataProvider?.data != nil,
          CGImageSourceGetStatusAtIndex(src, 0) == .statusComplete,
          let t = CGImageSourceCreateThumbnailAtIndex(src, 0, opts as CFDictionary),
          let c = canvas(t.width, t.height) else { exit(10) }
    c.draw(t, in: CGRect(x: 0, y: 0, width: t.width, height: t.height))
    guard let img = c.makeImage() else { exit(10) }
    pages = [img]
}

var out: [String] = [], text: [String] = []
for img in pages {
    let buf = NSMutableData()
    guard let d = CGImageDestinationCreateWithData(buf, "public.jpeg" as CFString, 1, nil) else { exit(14) }
    CGImageDestinationAddImage(d, img, [kCGImageDestinationLossyCompressionQuality: 0.88] as CFDictionary)
    guard CGImageDestinationFinalize(d) else { exit(14) }
    out.append((buf as Data).base64EncodedString())
    let r = VNRecognizeTextRequest()
    r.recognitionLevel = .accurate
    r.usesLanguageCorrection = false
    do { try VNImageRequestHandler(cgImage: img, options: [:]).perform([r]) } catch { exit(15) }
    text.append((r.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n"))
}
FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: ["pages": out, "text": text]))
