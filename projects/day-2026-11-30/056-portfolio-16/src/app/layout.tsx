import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "동영상 편집 포트폴리오",
  description: "편집한 영상과 편집 포인트를 정리하고, 영상 제목으로 검색할 수 있다. 방문자가 영상에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
