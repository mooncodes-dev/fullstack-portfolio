import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "반려견 훈련 포럼",
  description: "반려견 훈련 질문과 노하우를 나누고, 훈련 사진을 파일로 업로드할 수 있다. 방문자가 게시글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
