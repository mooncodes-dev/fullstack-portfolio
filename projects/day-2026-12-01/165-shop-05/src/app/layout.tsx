import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 석고 방향제 상점",
  description: "수제 석고 방향제와 몰드 소품을 판매하고, 방향제 이름으로 상품을 검색할 수 있다. 방문자가 상품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
