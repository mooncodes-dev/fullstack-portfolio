import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 된장 상점",
  description: "직접 담근 된장과 장류를 판매하고, 방문자가 상품에 댓글을 남길 수 있다. 상품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
