import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "반려식물 포럼",
  description: "반려식물 키우기 질문과 답변을 나누고, 식물 사진을 파일로 업로드할 수 있다. 방문자가 게시글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
