import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "바리스타 라떼아트 포트폴리오",
  description: "라떼아트와 커피 작품을 포트폴리오로 정리하고, 라떼아트 사진을 파일로 업로드할 수 있다. 방문자가 작품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
