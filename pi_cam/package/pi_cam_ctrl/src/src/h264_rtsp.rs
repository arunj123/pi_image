use std::io::{self, BufRead, BufReader, Read, Write};
use std::net::TcpStream;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use crate::ws::base64_encode;

const MAX_RTP_PAYLOAD: usize = 1380; // Safe MTU payload for RTSP interleaved TCP

/// Streams raw Annex-B H.264 bytes from `rpicam-vid` stdout directly to local MediaMTX
/// over RTSP interleaved TCP (RFC 6184) with zero transcoding and minimal allocations.
pub fn stream_h264_to_rtsp<R: Read>(
    mut reader: R,
    rtsp_port: u16,
    rtsp_path: &str,
    fps: u32,
    stop: &Arc<AtomicBool>,
    frame_counter: &Arc<AtomicU64>,
) -> io::Result<()> {
    let mut sps: Option<Vec<u8>> = None;
    let mut pps: Option<Vec<u8>> = None;
    let mut rtsp: Option<RtspPublisher> = None;

    let mut read_buf = vec![0u8; 64 * 1024];
    let mut acc = Vec::with_capacity(256 * 1024);
    let mut rtp_buf = Vec::with_capacity(MAX_RTP_PAYLOAD + 32);

    while !stop.load(Ordering::Relaxed) {
        let n = reader.read(&mut read_buf)?;
        if n == 0 {
            break;
        }
        acc.extend_from_slice(&read_buf[..n]);

        // Extract complete Annex-B NAL units
        let mut cursor = 0usize;
        while let Some((nal_start, nal_end)) = next_annexb_nal(&acc, cursor) {
            let nal = &acc[nal_start..nal_end];
            cursor = nal_end;

            if nal.is_empty() {
                continue;
            }
            let nal_type = nal[0] & 0x1F;
            match nal_type {
                7 => sps = Some(nal.to_vec()),
                8 => pps = Some(nal.to_vec()),
                _ => {}
            }

            // Connect to MediaMTX once we have SPS & PPS from the hardware encoder
            if rtsp.is_none() {
                if let (Some(ref s), Some(ref p)) = (&sps, &pps) {
                    match RtspPublisher::connect(rtsp_port, rtsp_path, s, p, fps) {
                        Ok(pub_conn) => {
                            eprintln!(
                                "[H264->RTSP] Connected to rtsp://127.0.0.1:{}/{}",
                                rtsp_port, rtsp_path
                            );
                            rtsp = Some(pub_conn);
                        }
                        Err(e) => {
                            eprintln!("[H264->RTSP] Waiting for MediaMTX ({})", e);
                            std::thread::sleep(Duration::from_millis(500));
                            continue;
                        }
                    }
                } else {
                    continue;
                }
            }

            if let Some(ref mut pub_conn) = rtsp {
                // VCL NAL units (1 = non-IDR slice, 5 = IDR keyframe) advance frame counter & timestamp
                let is_vcl = nal_type == 1 || nal_type == 5;
                if let Err(e) = pub_conn.send_nal(nal, is_vcl, &mut rtp_buf) {
                    eprintln!("[H264->RTSP] Publish error ({}); will reconnect", e);
                    rtsp = None;
                } else if is_vcl {
                    frame_counter.fetch_add(1, Ordering::Relaxed);
                }
            }
        }

        if cursor > 0 {
            acc.drain(..cursor);
        }
        // Guard against unbounded buffer growth if stream has corrupt data
        if acc.len() > 2 * 1024 * 1024 {
            acc.clear();
        }
    }

    Ok(())
}

/// Finds the next complete Annex-B NAL unit starting at or after `offset`.
/// Returns `(nal_payload_start, next_start_code_pos)`.
pub fn next_annexb_nal(buf: &[u8], offset: usize) -> Option<(usize, usize)> {
    let first = find_start_code(buf, offset)?;
    let nal_start = first.0 + first.1;
    let second = find_start_code(buf, nal_start)?;
    Some((nal_start, second.0))
}

/// Returns `(start_code_index, start_code_len)` for `00 00 01` or `00 00 00 01`.
fn find_start_code(buf: &[u8], mut i: usize) -> Option<(usize, usize)> {
    let len = buf.len();
    while i + 3 <= len {
        if buf[i] == 0 && buf[i + 1] == 0 {
            if buf[i + 2] == 1 {
                return Some((i, 3));
            }
            if i + 4 <= len && buf[i + 2] == 0 && buf[i + 3] == 1 {
                return Some((i, 4));
            }
        }
        i += 1;
    }
    None
}

struct RtspPublisher {
    stream: TcpStream,
    seq: u16,
    ssrc: u32,
    start_instant: Instant,
    fps: u32,
    frame_idx: u64,
}

impl RtspPublisher {
    fn connect(port: u16, path: &str, sps: &[u8], pps: &[u8], fps: u32) -> io::Result<Self> {
        let mut stream = TcpStream::connect_timeout(
            &format!("127.0.0.1:{}", port).parse().unwrap(),
            Duration::from_secs(2),
        )?;
        stream.set_nodelay(true)?;
        stream.set_write_timeout(Some(Duration::from_secs(3)))?;
        stream.set_read_timeout(Some(Duration::from_secs(3)))?;

        let url = format!("rtsp://127.0.0.1:{}/{}", port, path);
        let profile_level = if sps.len() >= 4 {
            format!("{:02X}{:02X}{:02X}", sps[1], sps[2], sps[3])
        } else {
            "42E01F".to_string()
        };
        let sprop = format!("{},{}", base64_encode(sps), base64_encode(pps));
        let sdp = format!(
            "v=0\r\n\
             o=- 0 0 IN IP4 127.0.0.1\r\n\
             s=pi-cam-h264\r\n\
             c=IN IP4 127.0.0.1\r\n\
             t=0 0\r\n\
             m=video 0 RTP/AVP 96\r\n\
             a=rtpmap:96 H264/90000\r\n\
             a=fmtp:96 packetization-mode=1;profile-level-id={};sprop-parameter-sets={}\r\n\
             a=control:trackID=0\r\n",
            profile_level, sprop
        );

        let mut cseq = 1u32;
        let announce = format!(
            "ANNOUNCE {} RTSP/1.0\r\n\
             CSeq: {}\r\n\
             Content-Type: application/sdp\r\n\
             Content-Length: {}\r\n\
             \r\n{}",
            url,
            cseq,
            sdp.len(),
            sdp
        );
        stream.write_all(announce.as_bytes())?;
        let session = read_rtsp_response(&mut stream)?;

        cseq += 1;
        let setup = format!(
            "SETUP {}/trackID=0 RTSP/1.0\r\n\
             CSeq: {}\r\n\
             Transport: RTP/AVP/TCP;unicast;interleaved=0-1;mode=record\r\n\
             {}\r\n",
            url,
            cseq,
            session_header(&session)
        );
        stream.write_all(setup.as_bytes())?;
        let session = read_rtsp_response(&mut stream)?.or(session);

        cseq += 1;
        let record = format!(
            "RECORD {} RTSP/1.0\r\n\
             CSeq: {}\r\n\
             Range: npt=0.000-\r\n\
             {}\r\n",
            url,
            cseq,
            session_header(&session)
        );
        stream.write_all(record.as_bytes())?;
        let _ = read_rtsp_response(&mut stream)?;

        Ok(Self {
            stream,
            seq: 0,
            ssrc: 0x5049_4341, // "PICA"
            start_instant: Instant::now(),
            fps: fps.max(1),
            frame_idx: 0,
        })
    }

    fn send_nal(&mut self, nal: &[u8], is_vcl: bool, rtp_buf: &mut Vec<u8>) -> io::Result<()> {
        // Compute 90 kHz RTP timestamp from wall clock for tight WebRTC A/V sync & low jitter
        let ts = if is_vcl {
            self.frame_idx += 1;
            let elapsed_us = self.start_instant.elapsed().as_micros() as u64;
            ((elapsed_us * 90) / 1000) as u32
        } else {
            let elapsed_us = self.start_instant.elapsed().as_micros() as u64;
            ((elapsed_us * 90) / 1000) as u32
        };
        let _ = self.fps;

        if nal.len() <= MAX_RTP_PAYLOAD {
            self.write_rtp_packet(ts, is_vcl, nal, rtp_buf)?;
        } else {
            // RFC 6184 FU-A fragmentation
            let nal_header = nal[0];
            let fu_indicator = (nal_header & 0xE0) | 28; // Type 28 = FU-A
            let nal_type = nal_header & 0x1F;
            let payload = &nal[1..];
            let chunk_size = MAX_RTP_PAYLOAD - 2;
            let total_chunks = (payload.len() + chunk_size - 1) / chunk_size;

            for (idx, chunk) in payload.chunks(chunk_size).enumerate() {
                let start_bit = if idx == 0 { 0x80 } else { 0x00 };
                let end_bit = if idx + 1 == total_chunks { 0x40 } else { 0x00 };
                let fu_header = start_bit | end_bit | nal_type;
                let marker = is_vcl && (idx + 1 == total_chunks);
                self.write_fua_packet(ts, marker, fu_indicator, fu_header, chunk, rtp_buf)?;
            }
        }
        Ok(())
    }

    fn write_rtp_packet(
        &mut self,
        ts: u32,
        marker: bool,
        payload: &[u8],
        buf: &mut Vec<u8>,
    ) -> io::Result<()> {
        let rtp_len = 12 + payload.len();
        buf.clear();
        // RTSP TCP interleaved header: '$' + channel 0 + 16-bit big-endian length
        buf.push(b'$');
        buf.push(0);
        buf.extend_from_slice(&(rtp_len as u16).to_be_bytes());
        self.push_rtp_header(buf, ts, marker);
        buf.extend_from_slice(payload);
        self.stream.write_all(buf)
    }

    fn write_fua_packet(
        &mut self,
        ts: u32,
        marker: bool,
        fu_indicator: u8,
        fu_header: u8,
        chunk: &[u8],
        buf: &mut Vec<u8>,
    ) -> io::Result<()> {
        let rtp_len = 12 + 2 + chunk.len();
        buf.clear();
        buf.push(b'$');
        buf.push(0);
        buf.extend_from_slice(&(rtp_len as u16).to_be_bytes());
        self.push_rtp_header(buf, ts, marker);
        buf.push(fu_indicator);
        buf.push(fu_header);
        buf.extend_from_slice(chunk);
        self.stream.write_all(buf)
    }

    fn push_rtp_header(&mut self, buf: &mut Vec<u8>, ts: u32, marker: bool) {
        self.seq = self.seq.wrapping_add(1);
        buf.push(0x80); // V=2, P=0, X=0, CC=0
        buf.push(if marker { 0x80 | 96 } else { 96 }); // PT=96 (H.264)
        buf.extend_from_slice(&self.seq.to_be_bytes());
        buf.extend_from_slice(&ts.to_be_bytes());
        buf.extend_from_slice(&self.ssrc.to_be_bytes());
    }
}

fn session_header(session: &Option<String>) -> String {
    match session {
        Some(s) => format!("Session: {}\r\n", s),
        None => String::new(),
    }
}

fn read_rtsp_response(stream: &mut TcpStream) -> io::Result<Option<String>> {
    let mut reader = BufReader::new(stream.try_clone()?);
    let mut status_line = String::new();
    reader.read_line(&mut status_line)?;
    if !status_line.contains("200") {
        return Err(io::Error::new(
            io::ErrorKind::Other,
            format!("RTSP error: {}", status_line.trim()),
        ));
    }

    let mut session = None;
    loop {
        let mut line = String::new();
        let n = reader.read_line(&mut line)?;
        if n == 0 || line == "\r\n" || line == "\n" {
            break;
        }
        if let Some(rest) = line.strip_prefix("Session:") {
            let id = rest.trim().split(';').next().unwrap_or("").trim();
            if !id.is_empty() {
                session = Some(id.to_string());
            }
        }
    }
    Ok(session)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_annexb_3_and_4_byte_start_codes() {
        let stream = [
            0x00, 0x00, 0x00, 0x01, 0x67, 0x42, 0xE0, 0x1F, // SPS
            0x00, 0x00, 0x01, 0x68, 0xCE, 0x3C, 0x80, // PPS
            0x00, 0x00, 0x00, 0x01, 0x65, 0x88, // IDR start
        ];
        let (s1, e1) = next_annexb_nal(&stream, 0).unwrap();
        assert_eq!(&stream[s1..e1], &[0x67, 0x42, 0xE0, 0x1F]);
        let (s2, e2) = next_annexb_nal(&stream, e1).unwrap();
        assert_eq!(&stream[s2..e2], &[0x68, 0xCE, 0x3C, 0x80]);
        assert!(next_annexb_nal(&stream, e2).is_none());
    }
}
