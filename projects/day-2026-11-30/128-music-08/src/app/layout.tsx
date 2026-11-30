import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "힙합 앨범 리뷰 사이트",
  description: "힙합 앨범 리뷰를 공유하고, 앨범 이름으로 리뷰를 검색할 수 있다. 방문자가 리뷰에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
