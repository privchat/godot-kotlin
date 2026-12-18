// Encode three high-contrast phases in a small, silent Ogg Theora file.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <theora/theoraenc.h>

static void emit(ogg_stream_state *stream, ogg_packet *packet) {
    int result = ogg_stream_packetin(stream, packet);
    assert(result == 0);
    ogg_page page;
    while (ogg_stream_flush(stream, &page)) {
        fwrite(page.header, 1, page.header_len, stdout);
        fwrite(page.body, 1, page.body_len, stdout);
    }
}

int main(void) {
    th_info info;
    th_info_init(&info);
    info.frame_width = info.pic_width = 32;
    info.frame_height = info.pic_height = 16;
    info.fps_numerator = 12;
    info.fps_denominator = 1;
    info.aspect_numerator = info.aspect_denominator = 1;
    info.pixel_fmt = TH_PF_420;
    info.quality = 63;
    th_enc_ctx *ctx = th_encode_alloc(&info);
    if (!ctx) return 1;
    th_comment comment;
    th_comment_init(&comment);
    ogg_stream_state stream;
    if (ogg_stream_init(&stream, 48)) return 1;
    ogg_packet packet;
    int result;
    while ((result = th_encode_flushheader(ctx, &comment, &packet)) > 0) emit(&stream, &packet);
    if (result < 0) return 1;
    unsigned char y[512], uv[128];
    memset(uv, 128, sizeof uv);
    th_ycbcr_buffer planes = {{32, 16, 32, y}, {16, 8, 16, uv}, {16, 8, 16, uv}};
    for (int frame = 0; frame < 36; ++frame) {
        for (int i = 0; i < 512; ++i) {
            int white = frame < 12 ? i % 32 < 16 : frame < 24 ? i % 32 >= 16 : i < 256;
            int pulse = (frame % 2) * 8;
            y[i] = white ? 235 - pulse : 16 + pulse;
        }
        if (th_encode_ycbcr_in(ctx, planes)) return 1;
        while ((result = th_encode_packetout(ctx, frame == 35, &packet)) > 0) emit(&stream, &packet);
        if (result < 0) return 1;
    }
    ogg_stream_clear(&stream);
    th_encode_free(ctx);
    th_comment_clear(&comment);
    th_info_clear(&info);
    return ferror(stdout);
}
