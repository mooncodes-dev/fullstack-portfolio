import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "아로마 디퓨저 온라인 상점",
  description: "아로마 디퓨저와 향초를 파는 상점으로, 디퓨저 사진을 파일로 업로드할 수 있다. 방문자가 상품에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
