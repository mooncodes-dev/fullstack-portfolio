import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "손글씨 포럼",
  description: "손글씨와 필기구 질문을 나누고, 손글씨 사진을 파일로 업로드할 수 있다. 방문자가 게시글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
