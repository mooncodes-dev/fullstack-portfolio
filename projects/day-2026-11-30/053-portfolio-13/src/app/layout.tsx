import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "사진작가 여행 포트폴리오",
  description: "여행지에서 찍은 사진 작품을 정리하고, 여행지 이름으로 검색할 수 있다. 방문자가 사진에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
