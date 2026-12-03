import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "시골 할머니의 자기소개 페이지",
  description: "시골 할머니의 손맛 음식과 옛날 이야기를 소개하고, 음식 사진을 파일로 업로드할 수 있다. 방문자가 이야기에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
