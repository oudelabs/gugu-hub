// SPDX-License-Identifier: MIT
// Copyright (c) 2026 OUDE (Hangzhou Oude Network Technology Co., Ltd.)
//
// G4 节点运行接口，abi 1。
//
// 本文件是节点程序与 App 之间二进制布局的唯一定义，GPU（WGSL）与 CPU（WASM）共用。
// 说明见同目录的 node-interface.md。编译每个 GPU 程序时把本文件拼接在节点源码之前；
// 节点源码中的标识符不得以 G4、g4_ 或 G4_ 开头。
//
// 布局约定：
// - 小端；标量只有 u32、i32、f32；向量只有 vec2<f32>、vec4<f32>，不使用 vec3。
// - 定长结构与变长结构的头部长度是 16 的倍数。尾数组按实际数量计入逻辑长度；reserved 字段写 0，读取方忽略。
// - 在 WASM 线性内存中按同样的偏移排列，每个结构的起始地址 16 字节对齐。
// - 已发布级别的结构大小、字段偏移、数组 stride、包头与尾数组起始位置全部冻结，
//   不得靠末尾追加字段改变已有布局；App 按节点显式选用的结构与绑定提供对应布局。
// - 新能力使用显式的新结构、绑定或 semantic，并提高 abi；不得改写已有布局或行为。
//   例外：带 present 位掩码的结构，可在更高 abi 中用新的 present 位启用其 reserved 字段；
//   旧节点不认识新位，读到的仍按 reserved 忽略，已有字段与位的含义不变。
// - abi 1 以 2026-12-03 的布局为首发基准。
// - 注释中的数字是字节偏移；present 位掩码中的位表示对应字段存在，不存在的字段为 0。

// ---------------------------------------------------------------------------
// 枚举常量。

const G4_EVENT_TOUCH: u32 = 1u;
const G4_EVENT_SHAKE: u32 = 2u;
const G4_EVENT_AUDIO_ONSET: u32 = 3u;
const G4_AUDIO_DISCONTINUITY: u32 = 1u;
const G4_AUDIO_MICROPHONE: u32 = 2u;

const G4_PHASE_BEGAN: u32 = 0u;
const G4_PHASE_MOVED: u32 = 1u;
const G4_PHASE_ENDED: u32 = 2u;
const G4_PHASE_CANCELLED: u32 = 3u;

const G4_SIGNAL_SDR: u32 = 1u;
const G4_SIGNAL_HDR: u32 = 2u;
const G4_SIGNAL_SCENE: u32 = 3u;

const G4_PRIMARIES_UNKNOWN: u32 = 0u;
const G4_PRIMARIES_BT709: u32 = 1u;
const G4_PRIMARIES_DISPLAY_P3: u32 = 2u;
const G4_PRIMARIES_BT2020: u32 = 3u;

const G4_CAMERA_UNKNOWN: u32 = 0u;
const G4_CAMERA_BACK: u32 = 1u;
const G4_CAMERA_FRONT: u32 = 2u;
const G4_CAMERA_EXTERNAL: u32 = 3u;

const G4_FLASH_OFF: u32 = 0u;
const G4_FLASH_ON: u32 = 1u;
const G4_FLASH_AUTO: u32 = 2u;

const G4_DEPTH_METRIC: u32 = 1u;
const G4_DEPTH_RELATIVE: u32 = 2u;

// ---------------------------------------------------------------------------
// 帧信息：@group(0) @binding(0)，WASM 中由 frame_ptr 写入。64 字节。

struct G4Frame {
  inputSize: vec2<f32>,          //  0 节点 input 的整图宽高（像素）
  outputSize: vec2<f32>,         //  8 本步输出资源的整图宽高
  outputOrigin: vec2<f32>,       // 16 本次写入区域左上角在输出整图中的像素坐标；不分块为 0
  maximumOutputSize: vec2<f32>,  // 24 App 允许的最大输出宽高
  time: f32,                     // 32 源流中的源帧时间（秒）
  deltaTime: f32,                // 36 本运行上下文距上一次已提交推进的秒数
  takeTime: f32,                 // 40 距本次录像或动态片段首帧的秒数
  substep: u32,                  // 44 本帧第几次子步，从 0 开始
  frameIndex: u32,               // 48 源流源帧序号的低 32 位
  seed: u32,                     // 52 本节点实例本帧的随机种子
  outputExtent: vec2<f32>,       // 56 本次写入区域的宽高；不分块时等于 outputSize
}

// ---------------------------------------------------------------------------
// 图像区域：@group(1) @binding(0) 为 array<G4Region>，按步骤 inputs 中图像的顺序，每个图像一项。16 字节。

struct G4Region {
  origin: vec2<f32>,             //  0 所绑定贴图左上角在该资源整图中的像素坐标；整图绑定为 0
  wholeSize: vec2<f32>,          //  8 该资源的整图宽高（像素）
}

// 整图绑定的贴图（材料、data 贴图）使用的区域。
fn g4_whole(t: texture_2d<f32>) -> G4Region {
  return G4Region(vec2<f32>(0.0), vec2<f32>(textureDimensions(t)));
}

// 按整图像素坐标读取，先夹取到整图，再夹取到所绑定的区域。
// 读取超出步骤 reads 声明范围的位置，结果没有意义。
fn g4_load(t: texture_2d<f32>, r: G4Region, p: vec2<i32>) -> vec4<f32> {
  let whole = vec2<i32>(r.wholeSize);
  let q = clamp(p, vec2<i32>(0), whole - vec2<i32>(1));
  let dims = vec2<i32>(textureDimensions(t));
  let local = clamp(q - vec2<i32>(r.origin), vec2<i32>(0), dims - vec2<i32>(1));
  return textureLoad(t, local, 0);
}

// 按整图归一化坐标双线性采样，边缘夹取。像素 (x, y) 的中心为 ((x + 0.5) / 宽, (y + 0.5) / 高)。
fn g4_bilinear(t: texture_2d<f32>, r: G4Region, uv: vec2<f32>) -> vec4<f32> {
  let p = uv * r.wholeSize - vec2<f32>(0.5);
  let base = floor(p);
  let f = p - base;
  let i = vec2<i32>(base);
  let a = g4_load(t, r, i);
  let b = g4_load(t, r, i + vec2<i32>(1, 0));
  let c = g4_load(t, r, i + vec2<i32>(0, 1));
  let d = g4_load(t, r, i + vec2<i32>(1, 1));
  return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

// ---------------------------------------------------------------------------
// 事件：WASM 中由 events_ptr 写入，只交给 advance。
// 触摸需求关闭、触摸通道失效与重新启用时，每个受影响运行上下文的下一次 advance 先交付 reset = 1；
// 停用时保留待 reset 标记至恢复，上下文结束则清理；停用事件不补发，重新启用等待新的真实开始。
// count 可以为 0，reset 仍须生效。单独的声音缺口不取消触点。

struct G4EventHeader {
  count: u32,                    //  0 本帧事件数，0…128
  eventSize: u32,                //  4 每条事件的字节数，abi 1 为 48；读取方按它跨到下一条
  reset: u32,                    //  8 1 表示先结束本运行上下文的旧按住，再读取本批事件
  reserved0: u32,                // 12
}

struct G4Event {                 // 紧接 G4EventHeader，共 count 条，每条 eventSize 字节
  kind: u32,                     //  0 G4_EVENT_*；跳过不认识的 kind
  phase: u32,                    //  4 触摸：G4_PHASE_*；摇晃和起音为 0
  pointer: u32,                  //  8 触点编号，0…4，同一次按住内不变；摇晃和起音为 0
  pressure: f32,                 // 12 0…1；设备不提供压力时按住期间为 1，结束、取消时为 0；摇晃和起音为 0
  start: vec2<f32>,              // 16 轨迹段起点；起音的低、中频强度
  end: vec2<f32>,                // 24 轨迹段终点；起音的高频强度、0
  startTime: f32,                // 32 起点的源流时间（秒），与 G4Frame.time 同一时基；摇晃为识别窗口起点，起音为起始时刻
  endTime: f32,                  // 36 终点的源流时间；摇晃为识别窗口终点，起音为确认时刻
  magnitude: f32,                // 40 摇晃为峰值（g），起音为总强度（0…1），触摸为 0
  reserved0: u32,                // 44
}

// ---------------------------------------------------------------------------
// 运行输入数据。每项以 available 开头：0 未就绪或未启用，1 就绪。
// GPU：@group(3) 中 data、advance 与 analyze 缓冲统一计序。第 k 项的缓冲为 @binding(2k)；
// 仅携带贴图的 data 项使用 @binding(2k + 1)。
// WASM：advance.inputs 中的各项按顺序写入 data_ptr，每项前有 16 字节 G4DataItemHeader。

struct G4DataItemHeader {
  byteLength: u32,               //  0 其后数据的字节数，不含补齐；下一项从 16 字节对齐处开始
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
}

// 推进与照片分析缓冲，WASM advance／analyze 写入，GPU 只读。16 字节，紧接 byteLength 字节的数据。
struct G4AdvanceBufferHeader {
  @align(16) byteLength: u32,    //  0 有效数据字节数，0 或 16 的倍数
  reserved0: u32,                //  4
  reserved1: u32,                //  8
  reserved2: u32,                // 12
}

// capture.datetime，64 字节。本地历法字段由 App 按公历计算。
// present：1 绝对时刻已知（unixSeconds、nanosecond 有效），2 UTC 偏移已知。
// 只知道本地时间、不知道偏移时，present 为 0，本地历法字段仍有效。
struct G4CaptureDatetime {
  available: u32,                //  0
  present: u32,                  //  4
  utcOffsetSeconds: i32,         //  8
  reserved0: u32,                // 12
  unixSecondsLow: u32,           // 16 Unix 秒（有符号 64 位）的低 32 位
  unixSecondsHigh: i32,          // 20 高 32 位
  nanosecond: u32,               // 24 0…999999999
  year: i32,                     // 28
  month: u32,                    // 32 1…12
  day: u32,                      // 36 1…31
  hour: u32,                     // 40 0…23
  minute: u32,                   // 44 0…59
  second: u32,                   // 48 0…59
  weekday: u32,                  // 52 1 星期一 … 7 星期日（ISO 8601）
  reserved1: u32,                // 56
  reserved2: u32,                // 60
}

// capture.random，32 字节。
struct G4CaptureRandom {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  values: vec4<f32>,             // 16 4 个 [0, 1) 的数，一次拍摄内不变
}

// capture.exif，48 字节。present：1 iso，2 exposureSeconds，4 fNumber，8 focalLengthMM，16 focalLength35mmMM，32 flashFired。
struct G4CaptureExif {
  available: u32,
  present: u32,                  //  4
  reserved0: u32,
  reserved1: u32,
  iso: f32,                      // 16
  exposureSeconds: f32,          // 20
  fNumber: f32,                  // 24
  focalLengthMM: f32,            // 28
  focalLength35mmMM: f32,        // 32
  flashFired: u32,               // 36 present 位 32，0 未闪，1 已闪
  reserved2: u32,
  reserved3: u32,
}

// capture.exposure，32 字节。present：1 compensationEV，2 renderedLuminance；两项都缺时整项未就绪。
// compensationEV 为画面比相机测光亮的档数，负值更暗，已含在像素中。
// renderedLuminance 为相机自己渲染的同一张照片在配方入口对应取景范围内的显示亮度中位数：线性 Display P3 亮度，0…1，已含曝光意图。
struct G4CaptureExposure {
  available: u32,                //  0
  present: u32,                  //  4
  reserved0: u32,
  reserved1: u32,
  compensationEV: f32,           // 16
  renderedLuminance: f32,        // 20
  reserved2: u32,
  reserved3: u32,
}

// capture.source，32 字节。配方入口画面的来源：signal 为 G4_SIGNAL_*（SDR 显示参考、HDR 显示参考、场景参考）；
// primaries 为来源原色 G4_PRIMARIES_*；whiteLevel 为来源截顶处在工作空间中的线性值（SDR 为 1），场景参考为 0。
struct G4CaptureSource {
  available: u32,
  signal: u32,                   //  4
  primaries: u32,                //  8
  reserved0: u32,
  whiteLevel: f32,               // 16
  reserved1: u32,
  reserved2: u32,
  reserved3: u32,
}

// capture.location，48 字节。WGS84 度；f32 约有 1 米精度。
struct G4CaptureLocation {
  available: u32,
  present: u32,                  // 4，位 1 海拔、2 垂直精度
  altitudeMeters: f32,           // 8，相对平均海平面，允许负值
  verticalAccuracyMeters: f32,   // 12
  latitude: f32,                 // 16 −90…90
  longitude: f32,                // 20 −180…180
  accuracyMeters: f32,           // 24 ≥ 0
  ageSeconds: f32,               // 28 定位时刻距拍摄时刻的秒数，≥ 0
  reserved0: u32,                // 32
  reserved1: u32,                // 36
  reserved2: u32,                // 40
  reserved3: u32,                // 44
}

// camera.state，96 字节。present：1 cameraToImage，2 focusPoint，4 zoomFactor，8 iso，16 exposureSeconds，
// 32 fNumber，64 whiteBalanceKelvin 与 whiteBalanceTint，128 flashMode，256 torchActive。
struct G4CameraState {
  available: u32,                //  0
  present: u32,                  //  4
  position: u32,                 //  8 G4_CAMERA_*
  reserved0: u32,                // 12
  cameraToImage: array<vec4<f32>, 2>, // 16 针孔坐标 (x/−z, y/−z) 到本节点输入归一化坐标的仿射变换，形式同 G4MaskData
  focusPoint: vec2<f32>,         // 48 对焦兴趣点，本节点输入归一化坐标，可超出 0…1
  zoomFactor: f32,               // 56 等效变焦倍数：同一机位广角主摄全幅视场与本节点输入视场之比，含采集裁切与软件变焦
  iso: f32,                      // 60
  exposureSeconds: f32,          // 64
  fNumber: f32,                  // 68
  whiteBalanceKelvin: f32,       // 72 相机白平衡所校正光源的相关色温（K）
  whiteBalanceTint: f32,         // 76 该光源的 Duv（CIE 1960 UCS 中到普朗克轨迹的有符号距离），正值偏绿
  flashMode: u32,                // 80 present 位 128，G4_FLASH_*（0 关闭，1 开启，2 自动）
  torchActive: u32,              // 84 present 位 256，实际持续照明，0 或 1
  reserved1: u32,                // 88
  reserved2: u32,                // 92
}

// image.presentation，16 字节。
struct G4ImagePresentation {
  available: u32,                //  0
  reserved0: u32,                //  4
  down: vec2<f32>,               //  8 观看方向下向量在本节点输入平面内的单位向量，x 向右、y 向下
}

// image.inputDomain，16 字节。
struct G4ImageInputDomain {
  available: u32,                //  0
  sceneReferred: u32,            //  4 0 显示参考，1 场景参考
  reserved0: u32,                //  8
  reserved1: u32,                // 12
}

// image.headroom，16 字节。本次渲染的目标线性峰值相对 SDR 参考白（1.0 为 SDR，> 1.0 为 HDR 目标余量）。
struct G4ImageHeadroom {
  available: u32,                //  0
  headroom: f32,                 //  4 线性目标峰值，>= 1.0；SDR 渲染为 1.0
  reserved0: u32,                //  8
  reserved1: u32,                // 12
}

// device.heading，32 字节。设备自然竖屏参考方向在水平面上的罗盘方位（平放取顶部投影，竖持平滑过渡至机背法向投影），角度制，顺时针。
struct G4DeviceHeading {
  available: u32,
  present: u32,                  // 位 1 真北、2 磁北、4 精度
  reserved0: u32,
  reserved1: u32,
  trueDegrees: f32,
  magneticDegrees: f32,
  accuracyDegrees: f32,
  reserved2: u32,
}

// audio.samples，64 字节定长头，尾部先放 channelCount 个扬声器标签，再放交错 f32 的位模式。
// 禁止用 arrayLength(&words) 代替 channelCount 与 frameCount（GPU 绑定可含尾部占位或对齐填充）。
struct G4AudioSamples {
  available: u32,                //  0
  flags: u32,                    //  4 G4_AUDIO_*
  sampleRateLow: u32,            //  8 IEEE 754 binary64 实际 Hz，低、高各 32 位
  sampleRateHigh: u32,           // 12
  channelCount: u32,             // 16
  frameCount: u32,               // 20
  firstSampleLow: u32,           // 24
  firstSampleHigh: u32,          // 28
  sourceTimeNanosLow: u32,       // 32
  sourceTimeNanosHigh: i32,      // 36
  frameZeroSourceNanosLow: u32,  // 40 G4Frame.time = 0 在源媒体时间线上的纳秒
  frameZeroSourceNanosHigh: i32, // 44
  sampleRate: f32,               // 48 实际采样率的 f32 近似值，供 GPU 直接使用
  reserved0: u32,                // 52
  reserved1: u32,                // 56
  reserved2: u32,                // 60
  words: array<u32>,             // 64
}

struct G4AudioLevel {
  time: f32,                     // 当前源流时间线上的短窗结束秒
  rms: f32,
  peak: f32,
  reserved0: u32,
  bandPower: array<f32, 64>,
}

// audio.levels，16 字节头，每条观测 272 字节；禁止用 arrayLength(&entries) 代替 count。
struct G4AudioLevels {
  available: u32,
  flags: u32,
  count: u32,
  stride: u32,
  entries: array<G4AudioLevel>,
}

// device.gravity，32 字节。
struct G4DeviceGravity {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  down: vec2<f32>,               // 16 本节点输入画面平面内的单位向量，x 向右、y 向下，水平镜像时 x 取反
  reserved3: vec2<f32>,
}

// device.acceleration，32 字节。单位 g，已去除重力；x 向画面右、y 向下（水平镜像时 x 取反），z 垂直屏幕向外。
struct G4DeviceAcceleration {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  value: vec4<f32>,              // 16 x、y、z，w 为 0
}

// device.rotationRate，32 字节。
struct G4DeviceRotationRate {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  value: vec4<f32>,              // 16 绕相机空间 x、y、z 轴的角速度（弧度／秒），右手定则；w 为 0
}

// device.attitude，32 字节。
struct G4DeviceAttitude {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  rotation: vec4<f32>,           // 16 单位四元数 (x, y, z, w)，把参考坐标系（z 竖直向上）的向量转到相机空间
}

// 一张脸，96 字节。定义见 node-interface.md 的「人脸」。
// transform 按行存放，按列向量作用：p_camera = M * vec4(p_canonical, 1)。
// M 把 MediaPipe 规范人脸模型（厘米）映射到相机空间：x 向画面右、y 向上、z 朝镜头；相机沿 -z 观察。
// M = [sR t; 0 0 0 1]，s > 0 为均匀缩放，R 为正交且行列式为 +1 的纯旋转，不含切变或反射。
// pose 先移除 s，再按右手主动旋转 R = Rz(-roll) * Rx(-pitch) * Ry(yaw) 分解；
// roll 正值为未镜像画面顺时针，yaw 正值为脸朝画面右，pitch 正值为抬头。
// roll、yaw 属于 [-pi, pi)，pitch 属于 [-pi/2, pi/2]；数值奇异区取 yaw = 0，反解见接口正文。
// bounds 与网格的二维坐标随节点输入做镜像映射，transform 与 pose 保持未镜像姿态。
struct G4Face {
  bounds: vec4<f32>,             //  0 x、y、宽、高，节点输入归一化坐标
  pose: vec4<f32>,               // 16 roll、yaw、pitch（弧度）、confidence（0…1）
  transform: array<vec4<f32>, 4>,// 32 4×4 面部变换矩阵，按行存放
}

// face.landmarks，3088 字节。
struct G4FaceLandmarks {
  available: u32,
  faceCount: u32,                //  4 0…32，不超过 maximumResults
  reserved0: u32,                //  8
  reserved1: u32,                // 12
  faces: array<G4Face, 32>,      // 16 前 faceCount 项有效，按外框面积从大到小，第一张面积最大
}

// face.mesh。
struct G4FaceMesh {
  available: u32,
  faceCount: u32,
  reserved0: u32,                //  8
  pointCount: u32,               // 12 每张脸的点数，由 capability 的 topology 决定
  faces: array<G4Face, 32>,      // 16
  points: array<vec4<f32>>,      // 3088 共 faceCount × pointCount 项：x、y 归一化；z 以头部中心为 0、与 x 同尺度、越近镜头越小；w 为 0
}

// person.mask、foreground.mask、skin.mask、sky.mask，64 字节，紧接一张贴图；贴图尺寸用 textureDimensions 取得。
struct G4MaskData {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  reserved3: vec4<f32>,          // 16
  imageToMask: array<vec4<f32>, 2>, // 32 节点输入归一化坐标 (u, v) 到贴图归一化坐标的仿射变换：
                                    //    mu = r0.x·u + r0.y·v + r0.z，mv = r1.x·u + r1.y·v + r1.z，w 为 0
}

// depth.map，64 字节，紧接一张贴图（rg16float：r 为深度值，g 为置信度）；与 G4MaskData 同形。
struct G4DepthData {
  available: u32,
  kind: u32,                     //  4 G4_DEPTH_*
  reserved0: u32,
  reserved1: u32,
  reserved2: vec4<f32>,          // 16
  imageToDepth: array<vec4<f32>, 2>, // 32 节点输入归一化坐标到贴图归一化坐标的仿射变换，形式同 G4MaskData
}

// motion.vectors，64 字节，紧接一张贴图（rgba16float：r、g 为位移，b 为置信度）；与 G4MaskData 同形。
struct G4MotionData {
  available: u32,
  reserved0: u32,
  deltaSeconds: f32,             //  8 本帧与参照帧的源流时间差（秒），> 0
  reserved1: u32,
  reserved2: vec4<f32>,          // 16
  imageToMotion: array<vec4<f32>, 2>, // 32 节点输入归一化坐标到贴图归一化坐标的仿射变换，形式同 G4MaskData
}

// text.raster，32 字节，紧接贴图。size 为 0 表示空字符串（贴图为 1×1、值为 0）。
struct G4TextRaster {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  size: vec2<f32>,               // 16 排版宽高（像素）
  baseline: f32,                 // 24 基线距贴图顶边的像素数
  reserved3: f32,
}

// recipe.input，64 字节，紧接贴图；贴图尺寸用 textureDimensions 取得。
struct G4RecipeInput {
  available: u32,
  reserved0: u32,
  reserved1: u32,
  reserved2: u32,
  reserved3: vec4<f32>,          // 16
  imageToInput: array<vec4<f32>, 2>, // 32 节点输入归一化坐标到配方入口图像归一化坐标的仿射变换，形式同 G4MaskData
}

// recipe.rawExposure，16 字节。
struct G4RecipeRawExposure {
  available: u32,                //  0
  developmentEV: f32,            //  4 照片 RAW 实际应用的显影曝光，相对解码器原始值（EV）
  reserved0: u32,                //  8
  reserved1: u32,                // 12
}
