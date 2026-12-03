import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "캘리그래퍼 포트폴리오 사이트",
  description: "캘리그래퍼의 손글씨 작품과 문구를 포트폴리오로 보여주고, 작품 이미지를 파일로 업로드할 수 있다. 방문자가 작품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
