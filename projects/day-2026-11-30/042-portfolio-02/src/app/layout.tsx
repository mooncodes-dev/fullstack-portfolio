import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "드론 촬영 포트폴리오",
  description: "드론으로 찍은 영상과 사진을 포트폴리오로 정리하고, 촬영 장소 이름으로 작품을 검색할 수 있다. 방문자가 작품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
