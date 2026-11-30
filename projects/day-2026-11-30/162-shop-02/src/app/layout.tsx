import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "반려견 덴탈 간식 상점",
  description: "반려견 덴탈 간식과 치아 건강 간식을 판매하고, 간식 사진을 파일로 업로드할 수 있다. 방문자가 상품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
