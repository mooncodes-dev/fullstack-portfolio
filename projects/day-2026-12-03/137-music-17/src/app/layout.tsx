import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "게임 음악 추천 플랫폼",
  description: "게임 음악과 OST를 추천하고, 게임 사진을 파일로 업로드할 수 있다. 방문자가 곡에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
