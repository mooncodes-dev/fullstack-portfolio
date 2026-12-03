import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "합창 음악 추천 플랫폼",
  description: "합창 곡과 합창단 공연을 추천하고, 공연 사진을 파일로 업로드할 수 있다. 방문자가 곡에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
