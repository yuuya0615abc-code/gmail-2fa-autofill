// swift-tools-version: 5.9
import PackageDescription

// iOS版の中核ロジック。UIやGmail接続を持たない純粋なロジックだけを置くことで、
// macOS上で `swift test` だけで検証できる(シミュレータもXcodeスキームも不要)。
// 抽出アルゴリズムの正は ../../shared/python/code_extractor.py。
// 辞書とテストコーパスは shared/ が唯一の正で、Resources/ 配下は
// `python scripts/sync_shared.py` が生成する複製。直接編集しないこと。
let package = Package(
    name: "TwoFACore",
    platforms: [
        .iOS(.v17),
        .macOS(.v13),
    ],
    products: [
        .library(name: "TwoFACore", targets: ["TwoFACore"]),
    ],
    targets: [
        .target(
            name: "TwoFACore",
            resources: [.process("Resources")]
        ),
        .testTarget(
            name: "TwoFACoreTests",
            dependencies: ["TwoFACore"],
            resources: [.process("Resources")]
        ),
    ]
)
