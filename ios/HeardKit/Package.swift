// swift-tools-version: 6.2
import PackageDescription

let package = Package(
    name: "HeardKit",
    platforms: [
        .iOS(.v26),
        .macOS(.v15),
    ],
    products: [
        .library(name: "HeardKit", targets: ["HeardKit"]),
    ],
    targets: [
        .target(
            name: "HeardKit",
            resources: [
                .copy("Resources/safety_rules.json"),
            ]
        ),
        .testTarget(
            name: "HeardKitTests",
            dependencies: ["HeardKit"],
            resources: [
                .copy("Resources/regex_labels.json"),
            ]
        ),
    ]
)
