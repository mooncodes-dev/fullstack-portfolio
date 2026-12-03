import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "아코디언 연주 공유 플랫폼",
  description: "아코디언 연주 영상과 악보를 공유하고, 연주 사진을 파일로 업로드할 수 있다. 방문자가 연주에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
