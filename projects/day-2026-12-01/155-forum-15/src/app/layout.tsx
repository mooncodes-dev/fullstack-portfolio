import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "차박 입문 포럼",
  description: "차박 입문 질문과 차박 장소 추천을 나누고, 장소 사진을 파일로 업로드할 수 있다. 방문자가 게시글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
