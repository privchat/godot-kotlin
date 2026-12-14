// Test-only Metal stage measurements. Both queues belong to live Godot devices.
#import <Metal/Metal.h>

static const char *stage_shader =
    "#include <metal_stdlib>\n"
    "using namespace metal;\n"
    "vertex float4 grid(uint i [[vertex_id]]) {"
    "    constexpr uint2 corners[] = {{0,0},{0,1},{1,0},{1,0},{0,1},{1,1}};"
    "    uint cell = i / 6;"
    "    uint2 xy = uint2(cell % 320, cell / 320) + corners[i % 6];"
    "    return float4(float2(xy) / float2(160,90) - 1.0, 0, 1);"
    "}"
    "fragment uint4 paint(float4 p [[position]], constant uint& seed [[buffer(0)]]) {"
    "    uint n = (uint(p.x) + 320u * uint(p.y)) ^ seed;"
    "    for (uint j = 0; j < 768; ++j) { n ^= n << 13; n ^= n >> 17; n ^= n << 5; }"
    "    return uint4(seed, n & 255u, (n >> 8) & 255u, 255);"
    "}";

static int measure_stages(id<MTLCommandQueue> a, id<MTLCommandQueue> b,
                          id<MTLRasterizationRateMap> full, id<MTLRasterizationRateMap> half) {
    id<MTLDevice> device = a.device;
    if (!device || device != b.device || a == b || full.device != device || half.device != device ||
        ![device supportsCounterSampling:MTLCounterSamplingPointAtStageBoundary]) {
        return -1;
    }
    MTLCounterSampleBufferDescriptor *desc = [MTLCounterSampleBufferDescriptor new];
    for (id<MTLCounterSet> set in device.counterSets) {
        if ([set.name isEqual:MTLCommonCounterSetTimestamp]) {
            desc.counterSet = set;
            break;
        }
    }
    if (!desc.counterSet) {
        return -2;
    }
    desc.storageMode = MTLStorageModeShared;
    desc.sampleCount = 4;
    NSError *error = nil;
    id<MTLLibrary> lib = [device newLibraryWithSource:[NSString stringWithUTF8String:stage_shader] options:nil error:&error];
    if (!lib) {
        NSLog(@"Stage shader: %@", error);
        return -3;
    }
    MTLRenderPipelineDescriptor *pipeline = [MTLRenderPipelineDescriptor new];
    pipeline.vertexFunction = [lib newFunctionWithName:@"grid"];
    pipeline.fragmentFunction = [lib newFunctionWithName:@"paint"];
    pipeline.colorAttachments[0].pixelFormat = MTLPixelFormatRGBA8Uint;
    id<MTLRenderPipelineState> state = [device newRenderPipelineStateWithDescriptor:pipeline error:&error];
    if (!state) {
        NSLog(@"Stage pipeline: %@", error);
        return -4;
    }
    int overlapping = 0;
    for (unsigned round = 0; round < 10; ++round) {
        @autoreleasepool {
            id<MTLCommandBuffer> commands[2];
            id<MTLCounterSampleBuffer> counters[2];
            id<MTLTexture> textures[2];
            id<MTLCommandQueue> queues[] = {a, b};
            id<MTLRasterizationRateMap> maps[] = {full, half};
            for (unsigned i = 0; i < 2; ++i) {
                MTLSize size = [maps[i] physicalSizeForLayer:0];
                MTLTextureDescriptor *color = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Uint
                    width:size.width height:size.height mipmapped:NO];
                color.storageMode = MTLStorageModeShared;
                color.usage = MTLTextureUsageRenderTarget;
                textures[i] = [device newTextureWithDescriptor:color];
                counters[i] = [device newCounterSampleBufferWithDescriptor:desc error:&error];
                commands[i] = [queues[i] commandBuffer];
                if (!textures[i] || !counters[i] || !commands[i]) {
                    return -5;
                }
                MTLRenderPassDescriptor *pass = [MTLRenderPassDescriptor renderPassDescriptor];
                pass.rasterizationRateMap = maps[i];
                pass.colorAttachments[0].texture = textures[i];
                pass.colorAttachments[0].loadAction = MTLLoadActionClear;
                pass.colorAttachments[0].storeAction = MTLStoreActionStore;
                MTLRenderPassSampleBufferAttachmentDescriptor *samples = pass.sampleBufferAttachments[0];
                samples.sampleBuffer = counters[i];
                samples.startOfVertexSampleIndex = 0;
                samples.endOfVertexSampleIndex = 1;
                samples.startOfFragmentSampleIndex = 2;
                samples.endOfFragmentSampleIndex = 3;
                id<MTLRenderCommandEncoder> enc = [commands[i] renderCommandEncoderWithDescriptor:pass];
                if (!enc) {
                    return -6;
                }
                [enc setRenderPipelineState:state];
                [enc setViewport:(MTLViewport){0,0,320,180,0,1}];
                uint32_t seed = round * 2 + i + 1;
                [enc setFragmentBytes:&seed length:sizeof(seed) atIndex:0];
                [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:320*180*6];
                [enc endEncoding];
            }
            unsigned first = round % 2;
            [commands[first] commit];
            if (round < 2) {
                [commands[first] waitUntilCompleted];
            }
            [commands[1 - first] commit];
            [commands[1 - first] waitUntilCompleted];
            [commands[first] waitUntilCompleted];
            uint64_t t[2][4];
            for (unsigned i = 0; i < 2; ++i) {
                if (commands[i].status != MTLCommandBufferStatusCompleted) {
                    return -7;
                }
                NSData *raw = [counters[i] resolveCounterRange:NSMakeRange(0, 4)];
                if (raw.length != 4 * sizeof(MTLCounterResultTimestamp)) {
                    return -8;
                }
                const MTLCounterResultTimestamp *data = raw.bytes;
                for (unsigned j = 0; j < 4; ++j) {
                    t[i][j] = data[j].timestamp;
                    if (!t[i][j] || t[i][j] == MTLCounterErrorValue) {
                        return -9;
                    }
                }
                if (t[i][1] <= t[i][0] || t[i][3] <= t[i][2]) {
                    return -10;
                }
                uint8_t pixel[4];
                [textures[i] getBytes:pixel bytesPerRow:4 fromRegion:MTLRegionMake2D(32,32,1,1) mipmapLevel:0];
                uint32_t seed = round * 2 + i + 1;
                uint32_t word = (32 + 320 * 32) ^ seed;
                for (unsigned j = 0; j < 768; ++j) {
                    word ^= word << 13;
                    word ^= word >> 17;
                    word ^= word << 5;
                }
                if (pixel[0] != seed || pixel[1] != (word & 255) || pixel[2] != ((word >> 8) & 255) || pixel[3] != 255) {
                    return -11;
                }
                printf("METAL_STAGE round=%u queue=%u vertex=%llu,%llu fragment=%llu,%llu pixel=%u,%u,%u,%u\n",
                       round, i, t[i][0], t[i][1], t[i][2], t[i][3],
                       pixel[0], pixel[1], pixel[2], pixel[3]);
            }
            // Commit order need not equal scheduling order. Count each round once.
            bool crossed = false;
            for (unsigned i = 0; i < 2; ++i) {
                uint64_t start = MAX(t[i][2], t[1-i][0]);
                uint64_t end = MIN(t[i][3], t[1-i][1]);
                crossed |= end > start;
            }
            if (round < 2) {
                if (crossed || t[first][3] > t[1-first][0]) {
                    return -12;
                }
            } else if (crossed) {
                ++overlapping;
            }
        }
    }
    fflush(stdout);
    return overlapping;
}
